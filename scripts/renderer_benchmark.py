"""Measure renderer spikes in local Chromium with Playwright's Python bindings."""
import argparse
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
import math
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import traceback
from urllib.request import urlopen

from PIL import Image
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
RENDERERS = ("dom", "phaser", "pixi")
VIEWPORTS = ((360, 800, False), (390, 844, True), (430, 932, False), (768, 1024, False))
WORKLOAD = {"sprites": 200, "animated": 20, "overlays": 10}
ROOM_REFRESH_INTERVAL_MS = 1000 / 60
# Opaque fill colors from src/presentation/art.ts. Neither the room background,
# its overlay labels nor the surrounding page uses these colors.
ROOM_SPRITE_COLORS = {"leaf": (120, 166, 106), "cup": (168, 215, 206), "pot": (226, 167, 110)}
ROOM_COLOR_TOLERANCE = 5


def room_pixel_oracle(path):
    """Decode persisted PNG and verify that all three sprite kinds are visible."""
    with Image.open(path) as image:
        if image.format != "PNG":
            raise ValueError(f"Expected PNG evidence: {path}")
        # Transparent PNG pixels are not visible evidence of rendered sprites.
        rgba = image.convert("RGBA")
        rgb = Image.alpha_composite(Image.new("RGBA", rgba.size, "white"), rgba).convert("RGB")
        width, height = rgb.size
        colors = rgb.getcolors(maxcolors=width * height)
    # A minimum number and fraction of matching pixels excludes incidental tiny
    # patches; actual populated room screenshots substantially exceed this floor.
    minimum = max(100, math.ceil(width * height * .001))
    counts = {
        kind: sum(count for count, pixel in colors
                  if all(abs(channel - target) <= ROOM_COLOR_TOLERANCE
                         for channel, target in zip(pixel, color)))
        for kind, color in ROOM_SPRITE_COLORS.items()
    }
    if any(count < minimum for count in counts.values()):
        raise ValueError(f"Room sprite pixels missing: {path.name}: {counts}, minimum={minimum}")
    return {"width": width, "height": height, "minimumPixelsPerKind": minimum, "pixels": counts}


def capture_room(page, path, capture):
    if capture is None:
        page.screenshot(path=path)
    else:
        capture(page, path)
    return room_pixel_oracle(path)


def run(*command):
    return subprocess.check_output(command, cwd=ROOT, text=True).rstrip("\n")


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def source_identity():
    files = set(run("git", "ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0"))
    manifest = "\n".join(
        f"{file_hash(ROOT / name)}  {name}"
        for name in sorted(files)
        if name and (ROOT / name).is_file()
    )
    return {
        "head": run("git", "rev-parse", "HEAD"),
        "status": run("git", "status", "--short"),
        "source_sha256": hashlib.sha256(manifest.encode()).hexdigest(),
    }


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def navigate(page, base, renderer, mode):
    response = page.goto(f"{base}/renderer.html?renderer={renderer}&mode={mode}")
    assert response and response.ok, f"Renderer document response: {response}"
    page.wait_for_function("() => !!window.rendererSpike")
    info = page.evaluate("""() => {
        const { renderer, mode, workload, backend } = window.rendererSpike;
        return { renderer, mode, workload, backend };
    }""")
    assert info["renderer"] == renderer and info["mode"] == mode, info
    assert info["backend"] == ("dom" if renderer == "dom" else "webgl"), info
    return info


def cell(page, index):
    return page.locator(f'[data-cell="{index}"]')


def snapshot(page):
    return page.evaluate("window.rendererSpike.getSnapshot()")


def drag(page, source, target, touch):
    boxes = [cell(page, index).bounding_box() for index in (source, target)]
    assert all(boxes), boxes
    start, end = [(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2) for box in boxes]
    if touch:
        cdp = page.context.new_cdp_session(page)
        try:
            for event, point in (("touchStart", start), ("touchMove", end), ("touchEnd", None)):
                points = [{"x": point[0], "y": point[1]}] if point else []
                cdp.send("Input.dispatchTouchEvent", {"type": event, "touchPoints": points})
        finally:
            cdp.detach()
    else:
        page.mouse.move(*start)
        page.mouse.down()
        page.mouse.move(*end, steps=6)
        page.mouse.up()


def measured_drag(page, target, expected_message, touch, animation=False):
    page.evaluate("""({ expectedMessage, animation }) => {
        window.benchmarkDrag = new Promise((resolve, reject) => {
            const timeout = setTimeout(() => {
                observer.disconnect();
                reject(new Error('Drag feedback not observed'));
            }, 10000);
            let releasedAt;
            document.addEventListener('pointerup', () => {
                releasedAt = performance.now();
            }, { once: true, capture: true });
            const observer = new MutationObserver(() => {
                if (releasedAt === undefined ||
                    !document.querySelector('#message').textContent.includes(expectedMessage)) return;
                const feedbackAt = performance.now();
                const animating = animation &&
                    !!document.querySelector('[data-cell="1"][data-animating="true"]');
                observer.disconnect();
                clearTimeout(timeout);
                requestAnimationFrame(() => requestAnimationFrame(() => resolve({
                    pointerUpToDomFeedbackMs: feedbackAt - releasedAt,
                    pointerUpToSecondRafMs: performance.now() - releasedAt,
                    animationMarkerObserved: animating,
                })));
            });
            observer.observe(document.querySelector('#message'), {
                subtree: true, characterData: true, childList: true,
            });
        });
        // Keep page errors available for Playwright while the host dispatches input.
        window.benchmarkDrag.catch(() => {});
    }""", {"expectedMessage": expected_message, "animation": animation})
    drag(page, 0, target, touch)
    return page.evaluate("window.benchmarkDrag")


def board_case(browser, base, renderer, width, height, touch, out):
    viewport = {"width": width, "height": height}
    context = browser.new_context(viewport=viewport, device_scale_factor=1, has_touch=touch,
                                  is_mobile=touch, reduced_motion="no-preference")
    try:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.clock.set_fixed_time(datetime(2026, 1, 1, tzinfo=timezone.utc))
        info = navigate(page, base, renderer, "board")
        expect(page.locator("#energy")).to_have_text("8")
        expect(page.locator("#coins")).to_have_text("0")
        expect(cell(page, 0)).to_have_attribute("aria-label", "1: Чайный лист")
        initial = snapshot(page)
        assert len(initial["board"]) == 16
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        bounds = cell(page, 0).bounding_box()
        assert min(bounds["width"], bounds["height"]) >= 44
        page.screenshot(path=out / f"{renderer}-{width}-initial.png")

        reject_latency = measured_drag(page, 2, "одинаковые", touch)
        assert snapshot(page) == initial, "Invalid merge changed the snapshot"

        merge_latency = measured_drag(page, 1, "Получен новый предмет", touch, animation=True)
        expect(cell(page, 0)).to_have_attribute("aria-label", "1: Пусто")
        expect(cell(page, 1)).to_have_attribute("aria-label", "2: Чашка чая")
        assert merge_latency["animationMarkerObserved"], "Merge animation marker missing"
        merged = snapshot(page)
        assert merged["board"][0] is None
        assert merged["board"][1]["kind"] == "cup"
        assert merged["board"][1]["id"] not in (initial["board"][0]["id"], initial["board"][1]["id"])
        assert merged["revision"] == initial["revision"] + 1
        expect(page.locator("#order")).to_be_enabled()
        expect(cell(page, 1)).not_to_have_attribute("data-animating", "true")

        page.locator("#generate").click()
        expect(page.locator("#energy")).to_have_text("7")
        page.locator("#order").click()
        expect(page.locator("#coins")).to_have_text("12")
        expect(page.locator("#order")).to_be_disabled()
        committed = snapshot(page)
        page.reload()
        page.wait_for_function("() => !!window.rendererSpike")
        expect(page.locator("#coins")).to_have_text("12")
        expect(page.locator("#energy")).to_have_text("7")
        expect(cell(page, 0)).to_have_attribute("aria-label", "1: Чайный лист")
        assert snapshot(page) == committed, "Reload changed the committed snapshot"
        page.screenshot(path=out / f"{renderer}-{width}-completed.png")

        if width == 768:
            keyboard_case(browser, base, renderer, viewport)
        assert not errors, errors
        return {**info, "viewport": viewport, "input": "cdp_touch" if touch else "mouse",
                "initial": initial, "merged": merged, "reloaded": committed,
                "invalidDrag": reject_latency, "mergeDrag": merge_latency}
    finally:
        context.close()


def keyboard_case(browser, base, renderer, viewport):
    context = browser.new_context(viewport=viewport, device_scale_factor=1)
    try:
        page = context.new_page()
        navigate(page, base, renderer, "board")
        cell(page, 0).focus()
        page.keyboard.press("Enter")
        cell(page, 1).focus()
        page.keyboard.press("Enter")
        expect(cell(page, 1)).to_have_attribute("aria-label", "2: Чашка чая")
    finally:
        context.close()


def percentile(samples, proportion):
    return sorted(samples)[math.ceil(len(samples) * proportion) - 1]


def room_case(browser, base, renderer, seconds, warmup, index, out):
    context = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1,
                                  has_touch=True, is_mobile=True, reduced_motion="no-preference")
    try:
        return room_case_page(context.new_page(), base, renderer, seconds, warmup, index, out)
    finally:
        context.close()


def room_case_page(page, base, renderer, seconds, warmup, index, out, capture=None):
    """Optional capture(page, path) writes a PNG of the visible room."""
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    info = navigate(page, base, renderer, "room")
    assert info["workload"] == WORKLOAD, info
    environment = page.evaluate("""() => ({
        viewport: {width: innerWidth, height: innerHeight},
        screen: {width: screen.width, height: screen.height},
        devicePixelRatio, userAgent: navigator.userAgent, maxTouchPoints: navigator.maxTouchPoints,
        reducedMotion: matchMedia('(prefers-reduced-motion: reduce)').matches,
        visibilityState: document.visibilityState,
    })""")
    assert environment["visibilityState"] == "visible", environment
    # Mount readiness precedes the first composited Android frame. Warm up before
    # taking the visual baseline, then measure exactly the same sampling window.
    page.evaluate("""warmup => {
        window.roomSamplingInterrupted = document.hidden;
        document.addEventListener('visibilitychange', () => {
            if (document.hidden) window.roomSamplingInterrupted = true;
        });
        window.addEventListener('resize', () => { window.roomSamplingInterrupted = true; });
        return new Promise(resolve => setTimeout(resolve, warmup * 1000));
    }""", warmup)
    page.wait_for_function("window.rendererSpike.getRoomFrameCount() >= 3")
    start_pixels = capture_room(page, out / f"{renderer}-room-{index}-start.png", capture)
    result = page.evaluate("""seconds => {
        return new Promise((resolve, reject) => {
            const watchdog = setTimeout(
                () => reject(new Error('Room frame sampling stalled')),
                (seconds * 2 + 10) * 1000,
            );
            const count = () => window.rendererSpike.getRoomFrameCount();
            const intervalsMs = [];
            requestAnimationFrame(start => {
                let previous = start;
                const firstFrameCount = count();
                const sample = now => {
                    intervalsMs.push(now - previous);
                    previous = now;
                    if (now - start < seconds * 1000) {
                        requestAnimationFrame(sample);
                    } else {
                        clearTimeout(watchdog);
                        resolve({
                            durationMs: now - start,
                            roomFrames: count() - firstFrameCount,
                            intervalsMs,
                            interrupted: window.roomSamplingInterrupted,
                        });
                    }
                };
                requestAnimationFrame(sample);
            });
        });
    }""", seconds)
    end_pixels = capture_room(page, out / f"{renderer}-room-{index}-end.png", capture)
    raw = out / f"{renderer}-room-{index}-intervals.json"
    intervals = result.pop("intervalsMs")
    write_json(raw, intervals)
    assert not errors, errors
    assert result["roomFrames"] >= max(2, len(intervals) - 1), result["roomFrames"]
    assert not result["interrupted"], "Room sampling interrupted by visibility or viewport change"
    # Intervals above 1.5 times a 60 Hz refresh period are diagnostic only.
    slow_intervals = sum(value > ROOM_REFRESH_INTERVAL_MS * 1.5 for value in intervals)
    return {**info, **result, "pageEnvironment": environment, "intervals": len(intervals), "rawIntervals": raw.name,
            "roomPixels": {"start": start_pixels, "end": end_pixels},
            "meanFps": 1000 * len(intervals) / result["durationMs"],
            "p50Ms": percentile(intervals, 0.5), "p95Ms": percentile(intervals, 0.95),
            "p99Ms": percentile(intervals, 0.99), "maxMs": max(intervals),
            "intervalsAbove25Ms": slow_intervals}


def verified_room_artifacts(report, directory):
    """Recompute room aggregates; return required evidence files."""
    required = set()
    repeats = report["method"]["roomRepetitionsPerRenderer"]
    if not isinstance(repeats, int) or repeats < 1:
        raise ValueError("Invalid repetition count")
    room_cases = [(r["renderer"], r["run"]) for r in report["room"]]
    expected_rooms = [(renderer, i) for renderer in RENDERERS for i in range(1, repeats + 1)]
    if sorted(room_cases) != sorted(expected_rooms):
        raise ValueError("Incomplete room matrix")
    for row in report["room"]:
        prefix = f"{row['renderer']}-room-{row['run']}"
        raw = f"{prefix}-intervals.json"
        required.update((raw, f"{prefix}-start.png", f"{prefix}-end.png"))
        # Recompute independently from the saved PNGs; do not trust receipt
        # counters, nor the fact that the JS render loop was called.
        pixels = {stage: room_pixel_oracle(directory / f"{prefix}-{stage}.png")
                  for stage in ("start", "end")}
        if "roomPixels" in row and row["roomPixels"] != pixels:
            raise ValueError(f"{prefix}: inconsistent room pixel counts")
        if row["rawIntervals"] != raw or raw not in report["artifacts"]:
            raise ValueError(f"Missing interval artifact: {raw}")
        samples = json.loads((directory / raw).read_text())
        if not samples or not all(math.isfinite(v) and v >= 0 for v in samples):
            raise ValueError(f"Invalid frame intervals: {raw}")
        duration = math.fsum(samples)
        if duration <= 0 or duration + 1e-6 < 1000 * report["method"]["roomSecondsPerRun"]:
            raise ValueError(f"Short frame sample: {raw}")
        measurements = {"durationMs": duration, "intervals": len(samples),
                        "maxMs": max(samples), "meanFps": 1000 * len(samples) / duration,
                        "intervalsAbove25Ms": sum(v > 25 for v in samples)}
        for percent in (50, 95, 99):
            measurements[f"p{percent}Ms"] = percentile(samples, percent / 100)
        for key, measured in measurements.items():
            if not math.isclose(measured, row[key], rel_tol=1e-9, abs_tol=1e-8):
                raise ValueError(f"{prefix}: inconsistent {key}")

    return required


def verify_artifacts(receipt):
    report = json.loads(receipt.read_text())
    for name, digest in report["artifacts"].items():
        if Path(name).name != name or file_hash(receipt.parent / name) != digest:
            raise ValueError(f"Evidence hash mismatch: {name}")
    if report["status"] != "PASS":
        return 1
    if report["failures"] or report["source"] != report["sourceAfter"]:
        raise ValueError("PASS receipt contains failures or a changing source tree")

    required = {"build.log", "server.log"}
    board_cases = [(c["renderer"], c["viewport"]["width"], c["viewport"]["height"])
                   for c in report["board"]]
    expected = [(renderer, w, h) for renderer in RENDERERS for w, h, _ in VIEWPORTS]
    if sorted(board_cases) != sorted(expected):
        raise ValueError("Incomplete board matrix")
    for renderer, width, _ in board_cases:
        required.update(f"{renderer}-{width}-{stage}.png" for stage in ("initial", "completed"))

    required.update(verified_room_artifacts(report, receipt.parent))
    if "inputActions" in report["method"] or "input" in report:
        from renderer_input import verified_input_artifacts
        required.update(verified_input_artifacts(report, receipt.parent, RENDERERS))
    missing = required.difference(report["artifacts"])
    if missing:
        raise ValueError(f"Missing artifact hashes: {sorted(missing)}")
    print(f"Verified {len(report['artifacts'])} artifacts and frame summaries for {report['source']['head']}")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chromium-path", default=os.environ.get("CHROMIUM_PATH"))
    parser.add_argument("--seconds", type=float, default=120)
    parser.add_argument("--warmup", type=float, default=5)
    parser.add_argument("--repetitions", type=int, default=1)
    parser.add_argument("--input-actions", type=int, default=0,
                        help="also measure this many committed touch moves per renderer (minimum 50)")
    parser.add_argument("--verify", type=Path, help="verify artifact hashes from an existing receipt")
    parser.add_argument("--out", type=Path, default=ROOT / "evidence" / "renderer")
    args = parser.parse_args()
    if args.input_actions and args.input_actions < 50:
        parser.error("--input-actions must be zero or at least 50")
    if args.verify:
        return verify_artifacts(args.verify)
    if not (math.isfinite(args.seconds) and args.seconds > 0 and math.isfinite(args.warmup)
            and args.warmup >= 0 and args.repetitions >= 1):
        parser.error("seconds and repetitions must be positive, warmup must be nonnegative")
    timestamp = datetime.now(timezone.utc)
    out = args.out.resolve() / timestamp.strftime("%Y%m%dT%H%M%S.%fZ")
    out.mkdir(parents=True)
    identity = source_identity()
    report = {
        "timestamp_utc": timestamp.isoformat(), "cwd": str(ROOT), "source": identity,
        "command": [sys.executable, *sys.argv],
        "buildCommand": ["npm", "run", "build"],
        "environment": {
            "platform": platform.platform(), "architecture": platform.machine(),
            "hostCpuCount": os.cpu_count(), "python": sys.version, "node": run("node", "-v"),
            "npm": run("npm", "-v"), "playwright": version("playwright"),
        },
        "method": {
            "roomSecondsPerRun": args.seconds, "roomWarmupSeconds": args.warmup,
            "roomRepetitionsPerRenderer": args.repetitions, "roomWorkload": WORKLOAD,
            "roomMetric": "Main-thread requestAnimationFrame interval, no compositor present timestamps",
            "inputMetric": "Single sample per action and viewport; DOM mutation and second rAF are proxies",
            "targetDevice": "NOT_RUN",
        },
        "board": [], "room": [], "failures": [],
    }
    if args.input_actions:
        from renderer_input import INPUT_METRIC
        report["method"]["repeatedTouchMetric"] = INPUT_METRIC
        report["method"]["inputActions"] = args.input_actions
        report["input"] = []
    server = None
    staging = TemporaryDirectory(prefix="teahouse-renderer-")
    staging_path = Path(staging.name)
    try:
        with (out / "build.log").open("wb") as build_log:
            subprocess.run(report["buildCommand"], cwd=ROOT, stdout=build_log,
                           stderr=subprocess.STDOUT, check=True)
        dist = staging_path / "dist"
        shutil.copytree(ROOT / "dist", dist)
        report["distFiles"] = {
            str(path.relative_to(dist)): file_hash(path)
            for path in sorted(dist.rglob("*"))
            if path.is_file()
        }
        server_log_path = out / "server.log"
        with server_log_path.open("wb") as server_log:
            server = subprocess.Popen(
                ["node", str(ROOT / "scripts" / "serve.mjs")], cwd=staging_path,
                stdout=server_log, stderr=subprocess.STDOUT, env={**os.environ, "PORT": "0"},
            )
            for _ in range(50):
                if server.poll() is not None:
                    raise RuntimeError(f"Static server exited with {server.returncode}")
                base = server_log_path.read_text().strip()
                if base.startswith("http://127.0.0.1:"):
                    with urlopen(f"{base}/renderer.html", timeout=1):
                        break
                time.sleep(.1)
            else:
                raise RuntimeError("Renderer HTML unavailable from local static server")
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(executable_path=args.chromium_path)
                try:
                    cdp = browser.new_browser_cdp_session()
                    report["environment"].update(
                        chromiumExecutable=args.chromium_path or playwright.chromium.executable_path,
                        chromium=cdp.send("Browser.getVersion"),
                        gpu=cdp.send("SystemInfo.getInfo")["gpu"],
                        headless=True,
                    )
                    cdp.detach()
                    for renderer in RENDERERS:
                        for width, height, touch in VIEWPORTS:
                            label = f"{renderer} board {width}x{height}"
                            try:
                                result = board_case(browser, base, renderer, width, height, touch, out)
                                report["board"].append(result)
                                print(f"PASS {label}", flush=True)
                            except Exception:
                                report["failures"].append({"case": label, "error": traceback.format_exc()})
                                print(f"FAIL {label}", flush=True)
                    for index in range(1, args.repetitions + 1):
                        offset = (index - 1) % len(RENDERERS)
                        for renderer in RENDERERS[offset:] + RENDERERS[:offset]:
                            label = f"{renderer} room run {index}"
                            print(f"RUN {label}", flush=True)
                            try:
                                result = room_case(browser, base, renderer, args.seconds, args.warmup, index, out)
                                report["room"].append({**result, "run": index})
                                print(f"PASS {label}, p95={result['p95Ms']:.2f} ms", flush=True)
                            except Exception:
                                report["failures"].append({"case": label, "error": traceback.format_exc()})
                                print(f"FAIL {label}", flush=True)
                    if args.input_actions:
                        from renderer_input import collect_input_matrix
                        context = browser.new_context(viewport={"width": 390, "height": 844},
                                                      device_scale_factor=1, has_touch=True, is_mobile=True)
                        try:
                            collect_input_matrix(report, context, base, RENDERERS, out)
                        finally:
                            context.close()
                finally:
                    browser.close()
        assert len(report["board"]) == len(RENDERERS) * len(VIEWPORTS), "Board matrix incomplete"
        assert len(report["room"]) == len(RENDERERS) * args.repetitions, "Room matrix incomplete"
        baseline = report["board"][0]
        for case in report["board"]:
            for key in ("initial", "merged", "reloaded"):
                assert case[key] == baseline[key], f"{case['renderer']} diverged from common {key} snapshot"
    except Exception:
        report["failures"].append({"case": "benchmark", "error": traceback.format_exc()})
    finally:
        if server is not None and server.poll() is None:
            server.terminate()
            server.wait(timeout=5)
        staging.cleanup()
        report["sourceAfter"] = source_identity()
        if identity != report["sourceAfter"]:
            report["failures"].append({"case": "revision", "error": "Source changed during benchmark"})
        report["status"] = "FAIL" if report["failures"] else "PASS"
        report["artifacts"] = {path.name: file_hash(path) for path in sorted(out.iterdir()) if path.is_file()}
        write_json(out / "receipt.json", report)
        print(f"{report['status']} {out / 'receipt.json'}", flush=True)
    return int(bool(report["failures"]))


if __name__ == "__main__":
    sys.exit(main())
