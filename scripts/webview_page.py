"""Minimal single-target CDP adapter for the shared room and touch workloads.

The caller owns target selection and storage isolation. No Browser or Target
commands, emulation commands, storage wipes, or tab creation are performed.
"""
import base64
from dataclasses import dataclass
import json
from pathlib import Path
import time

import websocket


@dataclass
class NavigationResponse:
    status: int

    @property
    def ok(self):
        return 200 <= self.status < 300


class _Locator:
    def __init__(self, page, selector):
        self.page = page
        self.selector = selector

    def bounding_box(self):
        return self.page.evaluate("""selector => {
            const element = document.querySelector(selector);
            if (!element) return null;
            const rect = element.getBoundingClientRect();
            return {x: rect.x, y: rect.y, width: rect.width, height: rect.height};
        }""", self.selector)


class _TouchSession:
    def __init__(self, page):
        self.page = page

    def send(self, method, params=None):
        if method != "Input.dispatchTouchEvent":
            raise ValueError("Only touch dispatch is supported on the input session")
        return self.page.send(method, params)

    def detach(self):
        # The transport is already connected to the target, not a browser.
        pass


class WebViewPage:
    """Synchronous page APIs needed by room_case_page and run_input_case."""

    def __init__(self, websocket_url):
        self._ws = websocket.create_connection(websocket_url, timeout=30,
                                               suppress_origin=True)
        self._next_id = 0
        self._callbacks = []
        self._init_scripts = []
        self._documents = {}
        self.context = self
        try:
            for domain in ("Page", "Network", "Runtime"):
                self.send(f"{domain}.enable")
        except BaseException:
            self._ws.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        try:
            for identifier in self._init_scripts:
                self.send("Page.removeScriptToEvaluateOnNewDocument", {"identifier": identifier})
        finally:
            self._init_scripts.clear()
            self._ws.close()

    def _event(self, message):
        method, params = message.get("method"), message.get("params", {})
        if method == "Runtime.exceptionThrown":
            detail = params["exceptionDetails"]
            error = detail.get("exception", {}).get("description", detail["text"])
            for callback in self._callbacks:
                callback(error)
        elif method == "Network.responseReceived" and params["type"] == "Document":
            self._documents[(params["frameId"], params["loaderId"])] = params["response"]["status"]

    def _receive(self, deadline):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("CDP response timed out")
        self._ws.settimeout(remaining)
        try:
            message = json.loads(self._ws.recv())
        except websocket.WebSocketTimeoutException as error:
            raise TimeoutError("CDP response timed out") from error
        if "method" in message:
            self._event(message)
        return message

    def send(self, method, params=None, *, timeout=30):
        self._next_id += 1
        request_id = self._next_id
        self._ws.settimeout(timeout)
        self._ws.send(json.dumps({"id": request_id, "method": method, "params": params or {}}))
        deadline = time.monotonic() + timeout
        while True:
            message = self._receive(deadline)
            if message.get("id") != request_id:
                continue
            if "error" in message:
                raise RuntimeError(f"{method}: {message['error']}")
            return message["result"]

    def on(self, event, callback):
        if event != "pageerror":
            raise ValueError(f"Unsupported event: {event}")
        self._callbacks.append(callback)

    def evaluate(self, expression, arg=None):
        # The shared workloads use either JS functions (optionally with a JSON
        # argument) or expressions; resolve pending promises in both cases.
        source = (
            f"(() => {{const value = ({expression}); "
            f"return typeof value === 'function' ? value({json.dumps(arg)}) : value;}})()"
        )
        response = self.send("Runtime.evaluate", {
            "expression": source, "awaitPromise": True, "returnByValue": True,
        }, timeout=300)
        if "exceptionDetails" in response:
            detail = response["exceptionDetails"]
            raise RuntimeError(detail.get("exception", {}).get("description", detail["text"]))
        return response["result"].get("value")

    def wait_for_function(self, expression, timeout=30000):
        deadline = time.monotonic() + timeout / 1000
        while True:
            try:
                if self.evaluate(expression):
                    return
            except RuntimeError as error:
                # A newly navigated document can briefly have no context.
                if not any(text in str(error) for text in (
                    "Execution context was destroyed", "Cannot find context", "Inspected target navigated"
                )):
                    raise
            if time.monotonic() >= deadline:
                raise TimeoutError(f"Page condition not met: {expression}")
            time.sleep(.05)

    def goto(self, url):
        self._documents.clear()
        result = self.send("Page.navigate", {"url": url})
        if result.get("errorText") or not result.get("loaderId"):
            raise RuntimeError(f"Navigation failed: {result}")
        key = result["frameId"], result["loaderId"]
        deadline = time.monotonic() + 30
        while key not in self._documents:
            self._receive(deadline)
        status = self._documents[key]
        # Ensure subsequent Runtime evaluation is on the newly loaded document
        # rather than the previous document while the navigation commits.
        self.wait_for_function(f"""() => location.href === {json.dumps(url)}
            && document.readyState !== 'loading'""")
        return NavigationResponse(status)

    def reload(self):
        self._documents.clear()
        frame_id = self.send("Page.getFrameTree")["frameTree"]["frame"]["id"]
        self.send("Page.reload")
        deadline = time.monotonic() + 30
        while not any(frame == frame_id for frame, loader in self._documents):
            self._receive(deadline)
        # Await the new frame context even though its URL is identical.
        while True:
            tree = self.send("Page.getFrameTree")["frameTree"]["frame"]
            if (tree["id"], tree.get("loaderId")) in self._documents:
                break
            if time.monotonic() >= deadline:
                raise TimeoutError("Reload did not commit")
            time.sleep(.05)
        self.wait_for_function("document.readyState !== 'loading'")

    def add_init_script(self, script):
        result = self.send("Page.addScriptToEvaluateOnNewDocument", {"source": script})
        self._init_scripts.append(result["identifier"])

    def locator(self, selector):
        return _Locator(self, selector)

    def screenshot(self, *, path, scale="device"):
        if scale != "device":
            raise ValueError("Only unscaled device screenshots are supported")
        result = self.send("Page.captureScreenshot", {
            "format": "png", "fromSurface": True, "captureBeyondViewport": False,
        })
        Path(path).write_bytes(base64.b64decode(result["data"], validate=True))

    def new_cdp_session(self, page):
        if page is not self:
            raise ValueError("Only the selected page is supported")
        return _TouchSession(self)
