"""Build docs/visual-audit/review-<sha>/ for the FR-26 pack from evidence/ (byte copies).

Usage: python3 scripts/settings_review_pack.py <short-sha>
Pictures and the video are copied byte-for-byte; the receipt records sha256, size and
pixel dimensions for every image, and for the video how it was identified (ffprobe).
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path.cwd()
EVIDENCE = ROOT / "evidence"
SCREENS = [
    "settings-390x844-open.png",
    "settings-390x844-changed.png",
    "settings-390x844-applied.png",
    "settings-320x740-open.png",
    "settings-320x740-text150.png",
]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pixels(path):
    out = subprocess.check_output(["python3", "-c", (
        "from PIL import Image;import sys;im=Image.open(sys.argv[1]);print(im.width,im.height)"
    ), str(path)], text=True).split()
    return [int(out[0]), int(out[1])]


def probe(path):
    return subprocess.check_output(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=codec_name,width,height,r_frame_rate:format=duration", "-of", "json", str(path)],
        text=True)


def main():
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    short = subprocess.check_output(["git", "rev-parse", "--short=7", "HEAD"], text=True).strip()
    if len(sys.argv) > 1 and not sha.startswith(sys.argv[1]):
        raise SystemExit(f"HEAD {sha} does not match {sys.argv[1]}")
    target = ROOT / "docs" / "visual-audit" / f"review-{short}"
    target.mkdir(parents=True, exist_ok=True)
    screens = []
    for name in SCREENS:
        source = EVIDENCE / name
        if not source.exists():
            raise SystemExit(f"missing evidence: {source}")
        shutil.copy2(source, target / name)
        screens.append({
            "file": name, "sha256": digest(target / name), "bytes": (target / name).stat().st_size,
            "pixels": pixels(target / name), "source": f"evidence/{name}",
            "sourceSha256": digest(source), "identicalToSource": digest(source) == digest(target / name),
        })
    video = EVIDENCE / "settings-and-motion.webm"
    if not video.exists():
        raise SystemExit(f"missing evidence: {video} (run tests/settings_e2e.py)")
    shutil.copy2(video, target / "settings-and-motion.webm")
    meta = json.loads(probe(target / "settings-and-motion.webm"))
    stream = meta["streams"][0]
    receipt = {
        "revision": sha, "codeCommit": short,
        "note": ("Screens and the video are byte copies from evidence/. The 11-check receipt "
                 "(install/typecheck/fitness/content/unit/mutation/build/trace/http-smoke/browser/git-clean) "
                 "is produced by scripts/verify.py on this revision and is not duplicated here to avoid a "
                 "self-referential commit hash."),
        "screens": screens,
        "video": {
            "file": "settings-and-motion.webm", "sha256": digest(target / "settings-and-motion.webm"),
            "bytes": (target / "settings-and-motion.webm").stat().st_size,
            "source": str(video.relative_to(ROOT)),
            "identification": (
                "The only record_video=True flow in tests/settings_e2e.py (video_flow), published "
                "under the stable name evidence/settings-and-motion.webm by that test; "
                f"ffprobe reports {stream['codec_name']} {stream['width']}x{stream['height']} "
                f"{stream['r_frame_rate']} fps {float(meta['format']['duration']):.2f} s; the recording "
                "opens the panel, changes volume, mutes and unmutes, forces reduced motion, closes it, "
                "serves an order and triggers a refusal, then reopens the panel with the kept values."
            ),
        },
        "notRun": [
            "language switch (FR-31), music and haptics",
            "audio parity with Merge Teahouse (FR-32); the cue set is an AUTHOR_DECISION sample",
            "physical device / APK for this revision",
            "owner acceptance of the audio sample and defaults",
        ],
    }
    (target / "receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=1) + "\n")
    print(target)
    print(json.dumps({"screens": len(screens), "videoBytes": receipt["video"]["bytes"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
