"""Measure the packaged TeaHouse probe on the single Android System WebView page."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import traceback
from urllib.parse import urlsplit
from urllib.request import urlopen
from uuid import uuid4
from zipfile import ZipFile

from PIL import Image

from renderer_benchmark import (ROOT, RENDERERS, WORKLOAD, file_hash, room_case_page,
                                source_identity, verified_room_artifacts, write_json)
from renderer_input import INPUT_METRIC, route_action, run_input_case, verified_input_artifacts
from renderer_mobile import adb_command, android_display_capture, capture
from webview_pixels import board_pixels

PACKAGE = "org.teahouse.rendererprobe"
PHYSICAL = "ANDROID_PHYSICAL_OPERATOR_CONFIRMED"


def installed_build(adb, source):
    paths = adb("shell", "pm", "path", PACKAGE).splitlines()
    if len(paths) != 1 or not paths[0].startswith("package:/") or not paths[0].endswith("/base.apk"):
        raise ValueError("Install the standalone renderer probe debug APK first")
    with TemporaryDirectory() as work:
        apk = Path(work) / "base.apk"
        adb("pull", paths[0][len("package:"):], str(apk))
        with ZipFile(apk) as archive:
            revision = archive.read("assets/renderer-revision.txt").decode("ascii").strip()
            if archive.read("assets/renderer-source-state.txt").strip() != b"clean":
                raise ValueError("Installed APK was built from a dirty working tree")
            if revision != source["head"]:
                raise ValueError(f"Installed APK revision {revision!r} differs from checkout")
            manifest = {}
            for path in sorted((ROOT / "dist").rglob("*")):
                if path.is_file():
                    name = path.relative_to(ROOT / "dist").as_posix()
                    manifest[name] = file_hash(path)
                    if sha256(archive.read("assets/" + name)).hexdigest() != manifest[name]:
                        raise ValueError(f"Packaged renderer asset differs from build: {name}")
            return {"revision": revision, "apkSha256": file_hash(apk), "distFiles": manifest}


@contextmanager
def target(adb, renderer):
    from webview_page import WebViewPage
    trial = uuid4().hex
    base = f"https://{renderer}-{trial}.renderer.invalid"
    adb("shell", "am", "start", "-S", "-W", "-n", PACKAGE + "/.RendererActivity",
        "--es", "renderer", renderer, "--es", "trial", trial)
    pid = adb("shell", "pidof", PACKAGE)
    if not pid.isdecimal():
        raise ValueError("Cannot identify the probe process")
    port = adb("forward", "tcp:0", f"localabstract:webview_devtools_remote_{pid}")
    try:
        # The activity may be running before WebView publishes its page target.
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            try:
                with urlopen(f"http://127.0.0.1:{port}/json/list", timeout=2) as response:
                    pages = [item for item in json.load(response) if item.get("type") == "page"
                             and item.get("url") == base + "/benchmark-ready.html"]
                if len(pages) == 1:
                    break
            except (OSError, ValueError):
                pass
            time.sleep(.2)
        else:
            raise TimeoutError("The probe did not publish its expected WebView page")
        path = urlsplit(pages[0]["webSocketDebuggerUrl"]).path
        if not path.startswith("/devtools/page/"):
            raise ValueError("Unexpected DevTools page endpoint")
        with WebViewPage(f"ws://127.0.0.1:{port}{path}") as page:
            yield page, base
    finally:
        adb("forward", "--remove", "tcp:" + port)


def moving_leaf(state):
    return next(i for i, item in enumerate(state["board"]) if item and item["id"] == 1)


def capture_board(serial):
    capture_display = android_display_capture(serial)

    def capture_state(page, path, state):
        # A committed DOM frame can precede Android composition.
        deadline = time.monotonic() + 3
        while True:
            capture_display(page, path)
            try:
                board_pixels(path, moving_leaf(state))
                return
            except ValueError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(.1)
    return capture_state


def required_artifacts(report, directory):
    method = report["method"]
    physical = method["targetDevice"] == PHYSICAL
    if (method["targetDevice"] not in (PHYSICAL, "NOT_RUN") or
            method["runtime"] != "Android System WebView" or method["roomWorkload"] != WORKLOAD or
            (method["roomSecondsPerRun"], method["roomWarmupSeconds"]) != ((120, 5) if physical else (2, 1))):
        raise ValueError("Unexpected WebView measurement protocol")
    if (report["source"]["status"] or report["source"] != report["sourceAfter"] or
            report["installedBuild"]["revision"] != report["source"]["head"] or
            not re.fullmatch(r"[a-f0-9]{64}", report["installedBuild"]["apkSha256"])):
        raise ValueError("Source or installed build identity mismatch")
    device = report["environment"]["deviceBefore"]
    if physical == any(device[key] == "1" for key in ("ro.kernel.qemu", "ro.boot.qemu")):
        raise ValueError("Device type differs from reported transport")
    for row in report["room"] + report["input"]:
        if "; wv)" not in row["pageEnvironment"]["userAgent"]:
            raise ValueError("Missing WebView user agent")
    if any(row["interrupted"] or row["workload"] != WORKLOAD for row in report["room"]):
        raise ValueError("Interrupted or different room workload")
    _, first_target = route_action(0)
    for row in report["input"]:
        if row.get("screenshotScale") != "display":
            raise ValueError("Board evidence must come from the Android display")
        for stage, position in (("initial", moving_leaf(row["initial"])), ("first-move", first_target),
                                ("reloaded", moving_leaf(row["reloaded"]))):
            path = directory / f"{row['renderer']}-input-{stage}.png"
            board_pixels(path, position)
            with Image.open(path) as image:
                size = "%dx%d" % image.size
                if size != device["displaySize"].splitlines()[-1].split()[-1]:
                    raise ValueError(f"{path.name}: dimensions differ from the portrait display")
    if method["inputActions"] < 50:
        raise ValueError("Incomplete touch protocol")
    return ({"build.log"} | verified_room_artifacts(report, directory)
            | verified_input_artifacts(report, directory, RENDERERS, allow_display=True))


def verify(path):
    report = json.loads(path.read_text())
    for name, digest in report["artifacts"].items():
        if Path(name).name != name or file_hash(path.parent / name) != digest:
            raise ValueError(f"Artifact hash mismatch: {name}")
    if report["status"] != "PASS" or report["failures"]:
        return 1
    if required_artifacts(report, path.parent) - report["artifacts"].keys():
        raise ValueError("Missing WebView evidence")
    print(f"Verified WebView receipt for {report['source']['head']}; device: {report['method']['targetDevice']}")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=Path)
    parser.add_argument("--serial")
    kind = parser.add_mutually_exclusive_group()
    kind.add_argument("--emulator-smoke", action="store_true")
    kind.add_argument("--physical", action="store_true")
    parser.add_argument("--conditions")
    parser.add_argument("--input-actions", type=int, default=60)
    parser.add_argument("--repetitions", type=int, default=1)
    parser.add_argument("--out", type=Path, default=ROOT / "evidence" / "renderer-webview")
    args = parser.parse_args()
    if args.verify:
        return verify(args.verify)
    if not args.serial or not (args.emulator_smoke or (args.physical and args.conditions)):
        parser.error("Select an ADB serial and either --emulator-smoke or --physical --conditions TEXT")
    if args.input_actions < 50 or args.repetitions < 1:
        parser.error("Require at least 50 input actions and a positive repetition count")
    source = source_identity()
    if source["status"]:
        parser.error("Build and run the installed APK on the same clean Git revision")
    now = datetime.now(timezone.utc)
    out = args.out / now.strftime("%Y%m%dT%H%M%S.%fZ")
    out.mkdir(parents=True)
    seconds, warmup = (120, 5) if args.physical else (2, 1)
    method = {"runtime": "Android System WebView", "targetDevice": PHYSICAL if args.physical else "NOT_RUN",
              "roomSecondsPerRun": seconds, "roomWarmupSeconds": warmup, "roomWorkload": WORKLOAD,
              "roomRepetitionsPerRenderer": args.repetitions, "inputActions": args.input_actions,
              "repeatedTouchMetric": INPUT_METRIC, "roomScreenshotSource": "adb exec-out screencap",
              "inputScreenshotSource": "adb exec-out screencap"}
    env = {"operatorConditions": args.conditions}
    report = {"timestamp_utc": now.isoformat(), "method": method, "source": source, "environment": env,
              "room": [], "input": [], "failures": []}
    try:
        adb = adb_command(args.serial)
        device = env["deviceBefore"] = capture(adb)
        if any(device[key] == "1" for key in ("ro.kernel.qemu", "ro.boot.qemu")) != args.emulator_smoke:
            raise ValueError("ADB device differs from selected target type")
        env["provider"] = adb("shell", "dumpsys", "webviewupdate")
        with (out / "build.log").open("wb") as stream:
            subprocess.run(["npm", "run", "build"], cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT, check=True)
        report["installedBuild"] = installed_build(adb, source)
        for index in range(args.repetitions):
            offset = index % len(RENDERERS)
            for renderer in RENDERERS[offset:] + RENDERERS[:offset]:
                print(f"RUN {renderer} room {index + 1}", flush=True)
                with target(adb, renderer) as (page, base):
                    before = capture(adb)
                    case = room_case_page(page, base, renderer, seconds, warmup, index + 1,
                                          out, android_display_capture(args.serial))
                    report["room"].append({**case, "run": index + 1, "deviceBefore": before,
                                           "deviceAfter": capture(adb)})
        for renderer in RENDERERS:
            print(f"RUN {renderer} {args.input_actions} touch moves", flush=True)
            with target(adb, renderer) as (page, base):
                report["input"].append(run_input_case(page, base, renderer, out, args.input_actions,
                                                    capture_board(args.serial)))
    except Exception:
        report["failures"].append(traceback.format_exc())
    report["sourceAfter"] = source_identity()
    report["artifacts"] = {p.name: file_hash(p) for p in sorted(out.iterdir()) if p.is_file()}
    if not report["failures"]:
        try:
            required_artifacts(report, out)
        except Exception:
            report["failures"].append(traceback.format_exc())
    report["status"] = "FAIL" if report["failures"] else "PASS"
    write_json(out / "receipt.json", report)
    print(report["status"], out / "receipt.json", flush=True)
    return int(bool(report["failures"]))


if __name__ == "__main__":
    sys.exit(main())
