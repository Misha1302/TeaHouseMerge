"""Run the shared renderer room workload in an actual Android Chrome tab over USB ADB."""
import argparse
import json
from datetime import datetime, timezone
from importlib.metadata import version
import os
import platform
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import traceback
from urllib.request import urlopen

from playwright.sync_api import sync_playwright
from renderer_benchmark import (ROOT, RENDERERS, WORKLOAD, file_hash, room_case_page, run,
                                source_identity, verified_room_artifacts, write_json)


def adb_command(serial, timeout=30):
    def invoke(*args):
        try:
            return subprocess.check_output(["adb", "-s", serial, *args], text=True,
                                           stderr=subprocess.STDOUT, timeout=timeout).strip()
        except subprocess.CalledProcessError as error:
            raise RuntimeError(f"ADB {args[0]} exited {error.returncode}") from None
        except subprocess.TimeoutExpired:
            raise RuntimeError(f"ADB {args[0]} timed out") from None
    return invoke


def android_display_capture(serial, timeout=30):
    def capture_display(page, path):
        if not page.evaluate("document.visibilityState === 'visible'"):
            raise RuntimeError("The benchmark tab must be visible during display capture")
        with path.open("wb") as screenshot:
            subprocess.run(["adb", "-s", serial, "exec-out", "screencap", "-p"],
                           stdout=screenshot, timeout=timeout, check=True)
    return capture_display


def capture(adb):
    # Explicit allowlist, no device serial, account, full getprop or logcat.
    data = {key: adb("shell", "getprop", key) for key in (
        "ro.product.manufacturer", "ro.product.model", "ro.product.device",
        "ro.build.version.release", "ro.build.version.sdk", "ro.hardware",
        "ro.kernel.qemu", "ro.boot.qemu")}
    for key, command in {
        "displaySize": ("wm", "size"), "displayDensity": ("wm", "density"),
        "battery": ("dumpsys", "battery"), "thermal": ("dumpsys", "thermalservice"),
    }.items():
        try:
            data[key] = adb("shell", *command)
        except RuntimeError as error:
            data[key] = f"UNKNOWN ({error})"
    return data


def verify_mobile(receipt):
    report = json.loads(receipt.read_text())
    for name, digest in report["artifacts"].items():
        if Path(name).name != name or file_hash(receipt.parent / name) != digest:
            raise ValueError(f"Evidence hash mismatch: {name}")
    if report["status"] != "PASS":
        return 1
    if report["failures"] or report["source"] != report["sourceAfter"]:
        raise ValueError("PASS receipt contains failures or a changing source tree")
    method = report["method"]
    physical = method["targetDevice"] == "ANDROID_PHYSICAL_OPERATOR_CONFIRMED"
    if method["viewportEmulation"] or method["roomWorkload"] != WORKLOAD:
        raise ValueError("Invalid measurement method")
    if physical and (method["roomSecondsPerRun"] != 120 or method["roomWarmupSeconds"] != 5):
        raise ValueError("Invalid physical sample duration")
    for row in report["room"]:
        if row["interrupted"] or row["workload"] != WORKLOAD:
            raise ValueError("Room sampling invalid")
    required = {"build.log", "server.log"} | verified_room_artifacts(report, receipt.parent)
    if "inputActions" in report["method"] or "input" in report:
        from renderer_input import verified_input_artifacts
        required.update(verified_input_artifacts(report, receipt.parent, RENDERERS))
    missing = required.difference(report["artifacts"])
    if missing:
        raise ValueError(f"Missing artifact hashes: {sorted(missing)}")
    print(f"Verified {len(report['artifacts'])} artifacts; physical target: {method['targetDevice']}")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serial", help="ADB serial for an authorized, connected physical phone")
    parser.add_argument("--conditions", help="Operator observations: orientation, refresh mode, cooling, power, background apps")
    parser.add_argument("--emulator-smoke", action="store_true", help="ADB transport smoke on Android emulator, NOT_RUN physical target")
    parser.add_argument("--physical", action="store_true", help="Operator confirms this is physical hardware, not an emulator")
    parser.add_argument("--repetitions", type=int, default=1)
    parser.add_argument("--out", type=Path, default=ROOT / "evidence" / "renderer-mobile")
    parser.add_argument("--input-actions", type=int, default=0,
                        help="also measure this many committed touch moves per renderer (minimum 50)")
    parser.add_argument("--verify", type=Path)
    parser.add_argument("--desktop-cdp-smoke", help="Existing local desktop CDP endpoint, explicitly NOT_RUN target device")
    args = parser.parse_args()
    if args.input_actions and args.input_actions < 50:
        parser.error("--input-actions must be zero or at least 50")
    if args.verify:
        return verify_mobile(args.verify)
    if args.repetitions < 1:
        parser.error("positive repetitions required")
    smoke = bool(args.desktop_cdp_smoke)
    if smoke:
        if args.physical or args.serial or args.emulator_smoke:
            parser.error("desktop smoke cannot be marked physical")
        if not args.desktop_cdp_smoke.startswith("http://127.0.0.1:"):
            parser.error("desktop smoke endpoint must be loopback")
    elif args.emulator_smoke:
        if not args.serial or args.physical:
            parser.error("emulator smoke requires --serial, without --physical")
    elif not (args.serial and args.physical and args.conditions):
        parser.error("--serial, --physical and --conditions are required for an Android device run")

    start = datetime.now(timezone.utc)
    out = args.out.resolve() / start.strftime("%Y%m%dT%H%M%S.%fZ")
    out.mkdir(parents=True)
    identity = source_identity()
    seconds, warmup = (2, 1) if smoke or args.emulator_smoke else (120, 5)
    report = {
        "timestamp_utc": start.isoformat(), "source": identity,
        "method": {
            "targetDevice": "NOT_RUN" if smoke or args.emulator_smoke else "ANDROID_PHYSICAL_OPERATOR_CONFIRMED",
            "deviceTransport": "desktop CDP smoke" if smoke else ("Android emulator ADB smoke" if args.emulator_smoke else "ADB USB reverse + Chrome CDP"),
            "screenshotSource": "Playwright page" if smoke else "Android display via adb exec-out screencap",
            "inputScreenshotSource": "Playwright page at device scale",
            "viewportEmulation": False, "roomSecondsPerRun": seconds, "roomWarmupSeconds": warmup,
            "roomRepetitionsPerRenderer": args.repetitions, "roomWorkload": WORKLOAD,
            "roomMetric": "Main-thread requestAnimationFrame interval, no compositor present timestamps",
            "scope": "room and optional CDP touch samples; target WebView pending",
        },
        "buildCommand": ["npm", "run", "build"],
        "environment": {"operatorConditions": args.conditions, "nativeContexts": True,
                        "hostPlatform": platform.platform(), "python": sys.version,
                        "playwright": version("playwright")},
        "room": [], "failures": [],
    }
    if args.input_actions:
        from renderer_input import INPUT_METRIC
        report["method"]["repeatedTouchMetric"] = INPUT_METRIC
        report["method"]["inputActions"] = args.input_actions
        report["input"] = []
    server = None
    reverse = forward = None
    adb = None
    with TemporaryDirectory(prefix="teahouse-mobile-") as staging:
        try:
            report["environment"].update(node=run("node", "-v"), npm=run("npm", "-v"))
            if not smoke:
                report["environment"]["adb"] = run("adb", "version")
                adb = adb_command(args.serial)
                assert adb("get-state") == "device", "ADB target not authorized"
                device = capture(adb)
                report["environment"]["deviceBefore"] = device
                emulated = any(device[key] == "1" for key in ("ro.kernel.qemu", "ro.boot.qemu"))
                assert emulated == args.emulator_smoke, "ADB target does not match physical/emulator mode"
            with (out / "build.log").open("wb") as log:
                subprocess.run(report["buildCommand"], cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True)
            dist = Path(staging) / "dist"
            shutil.copytree(ROOT / "dist", dist)
            report["distFiles"] = {str(path.relative_to(dist)): file_hash(path)
                                   for path in sorted(dist.rglob("*")) if path.is_file()}
            with (out / "server.log").open("wb") as log:
                server = subprocess.Popen(["node", str(ROOT / "scripts" / "serve.mjs")],
                                          cwd=staging, stdout=log, stderr=subprocess.STDOUT,
                                          env={**os.environ, "PORT": "0"})
                for _ in range(50):
                    if server.poll() is not None:
                        raise RuntimeError("Local server exited")
                    base = (out / "server.log").read_text().strip()
                    if base.startswith("http://127.0.0.1:"):
                        with urlopen(base + "/renderer.html", timeout=1):
                            break
                    time.sleep(.1)
                else:
                    raise RuntimeError("Local server unavailable")
                if smoke:
                    endpoint = args.desktop_cdp_smoke
                else:
                    port = "tcp:" + base.rsplit(":", 1)[1]
                    adb("reverse", "--no-rebind", port, port)
                    reverse = port
                    forward = "tcp:" + adb("forward", "tcp:0", "localabstract:chrome_devtools_remote")
                    endpoint = "http://127.0.0.1:" + forward[4:]
                with sync_playwright() as playwright:
                    browser = playwright.chromium.connect_over_cdp(endpoint)
                    cdp = browser.new_browser_cdp_session()
                    report["environment"]["chromium"] = cdp.send("Browser.getVersion")
                    try:
                        report["environment"]["gpu"] = cdp.send("SystemInfo.getInfo")["gpu"]
                    except Exception:
                        report["environment"]["gpu"] = "UNKNOWN (CDP SystemInfo unavailable)"
                    cdp.detach()
                    context = browser.contexts[0]
                    for index in range(1, args.repetitions + 1):
                        offset = (index - 1) % len(RENDERERS)
                        for renderer in RENDERERS[offset:] + RENDERERS[:offset]:
                            page = None
                            print(f"RUN {renderer} room {index}", flush=True)
                            try:
                                if adb:
                                    before = capture(adb)
                                page = context.new_page()  # Existing native context; no viewport/device overrides.
                                page.bring_to_front()
                                capture_display = android_display_capture(args.serial) if adb else None
                                case = room_case_page(page, base, renderer, seconds, warmup, index, out, capture_display)
                                if adb:
                                    case["deviceBefore"] = before
                                    case["deviceAfter"] = capture(adb)
                                    assert "Android" in case["pageEnvironment"]["userAgent"], "Unexpected non-Android UA"
                                report["room"].append({**case, "run": index})
                                print(f"PASS {renderer}: p95={case['p95Ms']:.2f} ms", flush=True)
                            except Exception:
                                report["failures"].append({"case": f"{renderer} room {index}", "error": traceback.format_exc()})
                            finally:
                                if page:
                                    page.close()
                    if args.input_actions:
                        from renderer_input import collect_input_matrix
                        collect_input_matrix(report, context, base, RENDERERS, out)
                    # Do not close the user's browser or other pre-existing tabs.
        except Exception:
            report["failures"].append({"case": "runner", "error": traceback.format_exc()})
        finally:
            if adb:
                for flag, port in (("forward", forward), ("reverse", reverse)):
                    if port:
                        try:
                            adb(flag, "--remove", port)
                        except Exception:
                            report["failures"].append({"case": "cleanup", "error": traceback.format_exc()})
            if server is not None and server.poll() is None:
                server.terminate()
                server.wait(timeout=5)
            report["sourceAfter"] = source_identity()
            if report["sourceAfter"] != identity:
                report["failures"].append({"case": "revision", "error": "Source changed during benchmark"})
            if len(report["room"]) != len(RENDERERS) * args.repetitions:
                report["failures"].append({"case": "room matrix", "error": "Incomplete room matrix"})
            report["status"] = "FAIL" if report["failures"] else "PASS"
            report["artifacts"] = {path.name: file_hash(path) for path in sorted(out.iterdir()) if path.is_file()}
            write_json(out / "receipt.json", report)
            print(f"{report['status']} {out / 'receipt.json'}", flush=True)
    return int(bool(report["failures"]))


if __name__ == "__main__":
    sys.exit(main())
