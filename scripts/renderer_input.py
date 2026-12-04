"""Repeated trusted browser touch moves, measuring post-release feedback proxies.

No application hooks are altered. DOM feedback means the first MutationObserver
callback finding both source and destination aria-labels plus the new Session
snapshot. The second rAF is a main-thread proxy for paint opportunity, not a
compositor/display timestamp. Interactions before pointerup capture, including
touch hardware/OS and input queue delay, are outside these metrics.
"""
from datetime import datetime, timezone
import json
import math
import traceback
from urllib.parse import urlsplit
from uuid import uuid4
from pathlib import Path

from PIL import Image
from renderer_benchmark import RENDERERS, drag, navigate, percentile, snapshot, write_json

MIN_ACTIONS = 50
DEFAULT_ACTIONS = 60
CLOCK = datetime(2026, 1, 1, tzinfo=timezone.utc)
# Item 1 traverses the empty cells. Other items, blocked cell, energy,
# order and RNG remain unchanged. All adapters receive this same route.
ROUTE = (0, 4, 5, 6, 7, 11, 10, 9, 8, 4, 0)
METRICS = ("pointerUpToDomFeedbackMs", "pointerUpToSecondRafMs")
INPUT_METRIC = (
    "Capture-phase trusted touch pointerup performance.now() to MutationObserver "
    "seeing both changed cell labels and committed Session snapshot; same start "
    "to second requestAnimationFrame after that observation. Neither is a "
    "display-present timestamp; both exclude pre-capture input delay."
)
FIXTURE = {
    "schema": 1, "content": "spike-1", "revision": 0,
    "board": [{"id": 1, "kind": "leaf"}, {"id": 2, "kind": "leaf"},
              {"id": 3, "kind": "pot"}] + [None] * 13,
    "nextId": 4, "energy": 8, "coins": 0, "orderDone": False, "rng": 123,
    "clock": int(CLOCK.timestamp() * 1000), "deadline": None,
}


def route_action(index):
    step = index % (len(ROUTE) - 1)
    return ROUTE[step], ROUTE[step + 1]


def expected_move(previous, source, target):
    board = previous["board"].copy()
    assert board[source] == {"id": 1, "kind": "leaf"} and board[target] is None
    board[target], board[source] = board[source], None
    return {**previous, "board": board, "revision": previous["revision"] + 1}


def read_progress(page):
    """Read the actual committed IndexedDB record; never seed or overwrite."""
    return page.evaluate("""() => new Promise((resolve, reject) => {
        const open = indexedDB.open('teahouse-spike', 1);
        open.onerror = () => reject(open.error);
        open.onsuccess = () => {
            const db = open.result;
            const tx = db.transaction('progress', 'readonly');
            const request = tx.objectStore('progress').get('main');
            tx.oncomplete = () => { db.close(); resolve(request.result); };
            tx.onabort = () => { db.close(); reject(tx.error); };
        };
    })""")


def arm_measurement(page, source, target, revision):
    page.evaluate("""({ source, target, revision }) => {
        const from = document.querySelector(`[data-cell="${source}"]`);
        const to = document.querySelector(`[data-cell="${target}"]`);
        window.inputMeasurement = new Promise((resolve, reject) => {
            let releasedAt, feedbackAt, firstRafAt;
            const events = [];
            const aborter = new AbortController();
            const options = {capture: true, signal: aborter.signal};
            const cleanup = () => {
                clearTimeout(timeout);
                observer.disconnect();
                aborter.abort();
            };
            const fail = error => { cleanup(); reject(new Error(error)); };
            const timeout = setTimeout(() => fail('Touch feedback or second rAF not observed'), 10000);
            const interrupted = () => fail('Input sample interrupted');
            document.addEventListener('visibilitychange', () => {
                if (document.hidden) interrupted();
            }, options);
            window.addEventListener('resize', interrupted, options);
            const event = e => {
                const capturedAt = performance.now();
                if (e.pointerType !== 'touch' || !e.isTrusted || !e.isPrimary) {
                    fail('Non-primary, untrusted or non-touch event');
                    return;
                }
                const underPointer = document.elementFromPoint(e.clientX, e.clientY)
                    ?.closest('[data-cell]')?.dataset.cell;
                events.push({type: e.type, pointerId: e.pointerId, trusted: e.isTrusted,
                    pointerType: e.pointerType, cell: underPointer === undefined ? null : Number(underPointer),
                    capturedAtMs: capturedAt});
                if (e.type === 'pointercancel') fail('Touch was cancelled');
                if (e.type === 'pointerup') releasedAt = capturedAt;
            };
            for (const type of ['pointerdown','pointermove','pointerup','pointercancel']) {
                document.addEventListener(type, event, options);
            }
            const observer = new MutationObserver(() => {
                if (releasedAt === undefined || from.getAttribute('aria-label') !== `${source + 1}: Пусто`
                    || to.getAttribute('aria-label') !== `${target + 1}: Чайный лист`) return;
                const current = window.rendererSpike.getSnapshot();
                if (current.revision !== revision || current.board[source] !== null ||
                    current.board[target]?.id !== 1 || current.board[target]?.kind !== 'leaf') return;
                feedbackAt = performance.now();
                observer.disconnect();
                requestAnimationFrame(() => {
                    firstRafAt = performance.now();
                    requestAnimationFrame(() => {
                        const secondRafAt = performance.now();
                        cleanup();
                        resolve({
                            events, feedbackAtMs: feedbackAt, firstRafAtMs: firstRafAt,
                            secondRafAtMs: secondRafAt,
                            pointerUpToDomFeedbackMs: feedbackAt - releasedAt,
                            pointerUpToSecondRafMs: secondRafAt - releasedAt
                        });
                    });
                });
            });
            observer.observe(document.querySelector('#board'), {
                attributes: true, attributeFilter: ['aria-label'], subtree: true
            });
            if (document.hidden) interrupted();
        });
        window.inputMeasurement.catch(() => {});
    }""", {"source": source, "target": target, "revision": revision})


def aggregate(samples):
    return {metric: {"p50Ms": percentile([s[metric] for s in samples], .5),
                     "p95Ms": percentile([s[metric] for s in samples], .95),
                     "maxMs": max(s[metric] for s in samples)}
            for metric in METRICS}


def run_input_case(page, base, renderer, out, actions=DEFAULT_ACTIONS, capture_board=None):
    """Run on a fresh touch-enabled page; caller isolates its storage origin/context."""
    assert type(actions) is int and actions >= MIN_ACTIONS
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    # Freeze wall clock on this page and reload only. Real performance.now() and
    # rAF are deliberately retained, and other phone tabs remain unaffected.
    page.add_init_script(f"""(() => {{
        const NativeDate = Date;
        const fixed = {FIXTURE["clock"]};
        window.Date = new Proxy(NativeDate, {{
            apply() {{ return new NativeDate(fixed).toString(); }},
            construct(target, args, newTarget) {{
                return Reflect.construct(target, args.length ? args : [fixed], newTarget);
            }},
            get(target, name, receiver) {{
                return name === 'now' ? () => fixed : Reflect.get(target, name, receiver);
            }}
        }});
    }})();""")
    info = navigate(page, base, renderer, "board")
    environment = page.evaluate("""() => ({
        viewport: {width: innerWidth, height: innerHeight}, devicePixelRatio,
        maxTouchPoints: navigator.maxTouchPoints, visibility: document.visibilityState,
        userAgent: navigator.userAgent
    })""")
    assert environment["devicePixelRatio"] > 0 and environment["maxTouchPoints"] > 0
    assert environment["visibility"] == "visible"
    initial = snapshot(page)
    assert initial == read_progress(page) == FIXTURE
    prefix = f"{renderer}-input"
    out = Path(out)
    def capture(stage, state):
        if capture_board:
            capture_board(page, out / f"{prefix}-{stage}.png", state)
        else:
            page.screenshot(scale="device", path=out / f"{prefix}-{stage}.png")

    capture("initial", initial)
    samples = []
    previous = initial
    for index in range(actions):
        source, target = route_action(index)
        expected = expected_move(previous, source, target)
        arm_measurement(page, source, target, expected["revision"])
        drag(page, source, target, True)
        timing = page.evaluate("window.inputMeasurement")
        observed = snapshot(page)
        stored = read_progress(page)
        sample = {"action": index + 1, "from": source, "to": target,
                  "snapshot": observed, "stored": stored, **timing}
        verify_sample(sample, index, previous)
        samples.append(sample)
        previous = observed
        if index == 0:
            capture("first-move", observed)

    page.reload()
    page.wait_for_function("() => !!window.rendererSpike")
    reloaded = snapshot(page)
    assert reloaded == read_progress(page) == previous
    capture("reloaded", reloaded)
    assert not errors, errors
    raw = f"{prefix}-samples.json"
    write_json(out / raw, samples)
    row = {**info, "input": "cdp_touch", "pageEnvironment": environment,
           "screenshotScale": "display" if capture_board else "device", "actions": actions, "initial": initial, "final": previous, "reloaded": reloaded,
           "rawSamples": raw, "metrics": aggregate(samples)}
    verify_input_case(row, out, allow_display=capture_board is not None)
    return row


def verify_sample(sample, index, previous):
    source, target = route_action(index)
    if (sample["action"], sample["from"], sample["to"]) != (index + 1, source, target):
        raise ValueError("Incorrect action sequence")
    expected = expected_move(previous, source, target)
    if sample["snapshot"] != expected or sample["stored"] != expected:
        raise ValueError("Snapshot or persisted record differs from expected move")
    events = sample["events"]
    types = [event["type"] for event in events]
    if len(events) < 3 or types[0] != "pointerdown" or types[-1] != "pointerup" or any(
            value != "pointermove" for value in types[1:-1]):
        raise ValueError("Missing/extra pointer events")
    if any(event["trusted"] is not True or event["pointerType"] != "touch" or
           event["pointerId"] != events[0]["pointerId"] for event in events):
        raise ValueError("Invalid touch event provenance")
    if events[0]["cell"] != source or events[-1]["cell"] != target or events[-2]["cell"] != target:
        raise ValueError("Touch event coordinates did not reach planned cells")
    times = [event["capturedAtMs"] for event in events] + [
        sample["feedbackAtMs"], sample["firstRafAtMs"], sample["secondRafAtMs"]]
    if not all(type(value) in (int, float) and math.isfinite(value) and value >= 0
               for value in times) or times != sorted(times) or times[-1] <= times[-2]:
        raise ValueError("Invalid measurement timeline")
    release = events[-1]["capturedAtMs"]
    for metric, observed in zip(METRICS, (times[-3] - release, times[-1] - release)):
        if not math.isclose(sample[metric], observed, rel_tol=1e-9, abs_tol=1e-8):
            raise ValueError(f"Inconsistent latency: {metric}")


def verify_input_case(row, directory, *, allow_display=False):
    """Recompute aggregates and deterministic state sequence from raw evidence."""
    directory = Path(directory)
    renderer = row["renderer"]
    if renderer not in RENDERERS or row["mode"] != "board" or row["input"] != "cdp_touch":
        raise ValueError("Unexpected input test case")
    if row["backend"] != ("dom" if renderer == "dom" else "webgl"):
        raise ValueError("Unexpected renderer backend")
    env = row["pageEnvironment"]
    if (not all(type(env["viewport"][axis]) is int and env["viewport"][axis] > 0
                for axis in ("width", "height")) or not env["maxTouchPoints"] > 0 or
            not env["devicePixelRatio"] > 0 or env["visibility"] != "visible"):
        raise ValueError("Unexpected input test environment")
    raw = f"{renderer}-input-samples.json"
    if row["rawSamples"] != raw or type(row["actions"]) is not int or row["actions"] < MIN_ACTIONS:
        raise ValueError("Invalid raw artifact or sample count")
    samples = json.loads((directory / raw).read_text())
    if len(samples) != row["actions"] or row["initial"] != FIXTURE:
        raise ValueError("Incomplete input case or invalid initial fixture")
    previous = FIXTURE
    for index, sample in enumerate(samples):
        verify_sample(sample, index, previous)
        previous = sample["snapshot"]
    if row["final"] != previous or row["reloaded"] != previous:
        raise ValueError("Final or reloaded state is inconsistent with completed actions")
    if row["metrics"] != aggregate(samples):
        raise ValueError("Inconsistent input latency percentiles")
    scale = row.get("screenshotScale", "css")
    if scale not in ("css", "device") and not (allow_display and scale == "display"):
        raise ValueError("Invalid screenshot scale")
    ratio = env["devicePixelRatio"] if scale == "device" else 1
    expected_size = tuple(round(env["viewport"][axis] * ratio) for axis in ("width", "height"))
    required = {raw}
    for stage in ("initial", "first-move", "reloaded"):
        name = f"{renderer}-input-{stage}.png"
        with Image.open(directory / name) as image:
            if image.format != "PNG" or (scale != "display" and image.size != expected_size):
                raise ValueError(f"Invalid screenshot: {name}")
            image.verify()
        required.add(name)
    return required


def collect_input_matrix(report, context, base, renderers, out):
    # A native Chrome profile shares storage across tabs. Fresh loopback hostnames
    # isolate IndexedDB even when a random port is reused by a later invocation.
    run_id = uuid4().hex
    for renderer in renderers:
        page = context.new_page()
        try:
            page.bring_to_front()
            origin = f"http://{renderer}-{run_id}.localhost:{urlsplit(base).port}"
            row = run_input_case(page, origin, renderer, out, report["method"]["inputActions"])
            report["input"].append(row)
            print(f"PASS {renderer}: {row['actions']} committed touch moves", flush=True)
        except Exception:
            report["failures"].append({"case": f"{renderer} input", "error": traceback.format_exc()})
            print(f"FAIL {renderer} input", flush=True)
        finally:
            page.close()


def verified_input_artifacts(report, directory, renderers, *, allow_display=False):
    actions = report["method"].get("inputActions", 0)
    rows = report.get("input", [])
    if actions == 0 and not rows:
        return set()
    if type(actions) is not int or actions < 50:
        raise ValueError("Invalid input sample size")
    if sorted(row["renderer"] for row in rows) != sorted(renderers):
        raise ValueError("Incomplete touch input matrix")

    required = set()
    for row in rows:
        if row["actions"] != actions:
            raise ValueError("Input sample count does not match the declared protocol")
        required.update(verify_input_case(row, directory, allow_display=allow_display))
    return required
