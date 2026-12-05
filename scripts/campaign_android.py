"""Offline campaign smoke for an isolated Android emulator, installed clean APK."""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import time
from PIL import Image, ImageChops, ImageStat
from urllib.request import urlopen
from urllib.parse import urlsplit

from renderer_benchmark import ROOT, source_identity, write_json, file_hash
from renderer_mobile import adb_command, android_display_capture
from renderer_webview import PACKAGE, installed_build
from webview_page import WebViewPage

@contextmanager
def launch(adb, extra):
    started = time.monotonic()
    native = adb("shell", "am", "start", "-W", "-a", "android.intent.action.MAIN", "-c", "android.intent.category.LAUNCHER", "-n", PACKAGE + "/.RendererActivity", *extra)
    pid = adb("shell", "pidof", PACKAGE)
    port = adb("forward", "tcp:0", f"localabstract:webview_devtools_remote_{pid}")
    try:
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            try:
                with urlopen(f"http://127.0.0.1:{port}/json/list", timeout=2) as response:
                    pages = [item for item in json.load(response) if item.get("type") == "page"
                             and item.get("url", "").startswith("https://")]
                if len(pages) == 1:
                    break
            except (OSError, ValueError): pass
            time.sleep(.1)
        else:
            raise TimeoutError("WebView not ready")
        path = urlsplit(pages[0]["webSocketDebuggerUrl"]).path
        with WebViewPage(f"ws://127.0.0.1:{port}{path}") as page:
            page.wait_for_function("document.querySelectorAll('#board [data-cell]').length === 36 && !document.querySelector('#app').inert", timeout=120000)
            yield page, {"pid": pid, "amStart": native, "observedReadyMs": round((time.monotonic()-started)*1000)}
    finally:
        adb("forward", "--remove", "tcp:" + port)


def read_save(page):
    return page.evaluate("""() => new Promise((resolve, reject) => {
        const open = indexedDB.open('teahouse-garden', 1);
        open.onerror = () => reject(open.error);
        open.onsuccess = () => {
            const db = open.result, tx = db.transaction('progress', 'readonly');
            const request = tx.objectStore('progress').get('main');
            tx.oncomplete = () => { db.close(); resolve(request.result); };
            tx.onabort = () => { db.close(); reject(tx.error); };
        };
    })""")


def points(page, selector):
    rect = page.locator(selector).bounding_box()
    assert rect and rect["width"] and rect["height"], selector
    return {"x": rect["x"] + rect["width"]/2, "y": rect["y"]+rect["height"]/2}


def tap(page, selector):
    # CDP dispatch to native, non-emulated WebView; no scripted DOM click.
    page.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [points(page, selector)]})
    page.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})


def merge(page):
    a, b = (points(page, f'[data-cell="{i}"]') for i in (0, 1))
    page.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [a]})
    for i in range(1, 7):
        point = {k: a[k]+(b[k]-a[k])*i/6 for k in a}
        page.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [point]})
    page.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})


def wait_eq(page, selector, expected, prop="textContent"):
    page.wait_for_function(f"""() => document.querySelector({json.dumps(selector)})?.{prop} === {json.dumps(expected)}""", timeout=120000)


def frame_sample(page):
    return page.evaluate("""() => new Promise(resolve => {
        let start, prior; const deltas=[];
        function tick(t) {
            if (start===undefined) start=t; else deltas.push(t-prior);
            prior=t;
            if (t-start<5000) requestAnimationFrame(tick);
            else resolve({deltas, visible:document.visibilityState, spanMs:t-start});
        }
        requestAnimationFrame(tick)
    })""")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--serial", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    adb = adb_command(args.serial, timeout=120)
    assert adb("shell", "getprop", "ro.kernel.qemu") == "1"
    identity = source_identity()
    assert not identity["status"], identity
    args.out.mkdir(parents=True, exist_ok=False)
    report = {"source": identity, "installedBuild": installed_build(adb, identity),
              "scope": "Android emulator smoke; physical devices NOT_RUN; CDP touch events, read-only real IndexedDB, native ADB screenshots", "status":"FAIL"}
    assert adb("shell", "settings", "get", "global", "airplane_mode_on") == "1"
    report["environment"] = {"airplaneMode": 1,
        "wifi": adb("shell", "settings", "get", "global", "wifi_on"),
        "mobileData": adb("shell", "settings", "get", "global", "mobile_data"),
        "webview": adb("shell", "dumpsys", "webviewupdate"),
        "displaySize": adb("shell", "wm", "size"), "density": adb("shell", "wm", "density"),
        "sdk": adb("shell", "getprop", "ro.build.version.sdk")}
    assert report["environment"]["wifi"] == "0"
    default_network = next(line.strip() for line in adb("shell", "dumpsys", "connectivity").splitlines() if "Active default network:" in line)
    report["environment"]["defaultNetwork"] = default_network
    assert default_network == "Active default network: none"
    save_display = android_display_capture(args.serial, timeout=120)
    def snapshot(page, name):
        # UI DOM commit is not Android compositor presentation. Allow multiple frames and asset decode.
        page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
        time.sleep(4)
        target = args.out / (name+".png")
        last = args.out / (name+"-previous.png")
        save_display(page, last)
        # Require successive native frames to agree on the main illustration;
        # crop away Android clock/status bars before computing mean pixel difference.
        for attempt in range(4):
            time.sleep(2)
            save_display(page, target)
            with Image.open(last) as first, Image.open(target) as latest:
                box = (0, int(first.height*.16), first.width, int(first.height*.75))
                difference = ImageStat.Stat(ImageChops.difference(first.crop(box).convert("RGB"), latest.crop(box).convert("RGB"))).mean
            if max(difference) < 2:
                last.unlink()
                break
            target.replace(last)
        else:
            raise AssertionError(f"Native frames did not converge: {name}")
        saved = read_save(page)
        write_json(args.out / (name+".json"), saved)
        return saved
    try:
        with launch(adb, []) as (page, startup):
            report["startupFresh"] = startup
            report["page"] = page.evaluate("({url:location.href,ua:navigator.userAgent,online:navigator.onLine,width:innerWidth,height:innerHeight,dpr:devicePixelRatio})")
            # WebView may report online without INTERNET permission, OS confirms no network.
            errors = []
            page.on("pageerror", errors.append)
            wait_eq(page,"#energy","60")
            wait_eq(page,"#coins","0")
            initial = snapshot(page,"01-initial")
            assert initial["energy"] == 60 and initial["coins"] == 0
            assert [item["kind"] for item in initial["board"][:2]] == ["leaf", "leaf"]
            merge(page)
            wait_eq(page,'[data-cell="1"]',"cup","dataset.kind")
            merged = snapshot(page,"02-merged")
            assert merged["board"][0] is None and merged["board"][1]["kind"] == "cup"
            tap(page,"#order")
            wait_eq(page,"#coins","12")
            tap(page,"#tab-room")
            wait_eq(page,"#room-scene","0","dataset.stage")
            ordered = snapshot(page,"03-before-repair")
            assert ordered["progress"]["orders"] == 1 and ordered["coins"] == 12
            tap(page,"#repair")
            wait_eq(page,"#room-scene","1","dataset.stage")
            wait_eq(page,"#coins","0")
            snapshot(page,"04-repaired")
            before = read_save(page)
            assert before["progress"]["repairs"] == 1 and before["coins"] == 0
            report["roomFrames"] = frame_sample(page)
            report["roomFrames"]["metric"] = "main thread rAF intervals; not physical presents"
            assert not errors, errors
        adb("shell","am","force-stop",PACKAGE)
        try:
            adb("shell", "pidof", PACKAGE)
        except RuntimeError:
            pass  # pidof exits nonzero after verified process stop
        else:
            raise AssertionError("host process still alive after force-stop")
        with launch(adb, []) as (page, restored):
            report["startupRestore"] = restored
            wait_eq(page,"#room-scene","1","dataset.stage")
            assert page.evaluate("() => document.querySelector('#room-view').getBoundingClientRect().height > 0")
            after = read_save(page)
            assert before == after, (before,after)
            snapshot(page,"05-restored")
            report["persistedExactMatch"] = True
        assert source_identity() == identity
        report["environment"]["defaultNetworkAfter"] = next(line.strip() for line in adb("shell", "dumpsys", "connectivity").splitlines() if "Active default network:" in line)
        assert report["environment"]["defaultNetworkAfter"] == "Active default network: none"
        report["status"] = "PASS"
    finally:
        report["harnessSha256"] = file_hash(Path(__file__))
        report["artifacts"] = {p.name: file_hash(p) for p in args.out.iterdir() if p.is_file()}
        write_json(args.out/"receipt.json",report)
        print(report["status"], args.out/"receipt.json",flush=True)

if __name__=="__main__":
    main()
