"""Browser input regressions against the same fixture in every renderer."""
import os
from contextlib import contextmanager

from playwright.sync_api import expect, sync_playwright

from e2e import cell, center, drag, game, serve, stored_progress


def snapshot(page):
    return page.evaluate("window.rendererSpike.getSnapshot()")


def unchanged(page, expected):
    assert snapshot(page) == stored_progress(page) == expected
    expect(page.locator(".cell.selected")).to_have_count(0)


@contextmanager
def open_board(browser, url, renderer, touch=False):
    with game(browser, touch=touch) as page:
        page.goto(f"{url}/renderer.html?renderer={renderer}&mode=board")
        page.wait_for_function("window.rendererSpike?.mode === 'board'")
        yield page


def keyboard_and_mouse(browser, url, renderer):
    with open_board(browser, url, renderer) as page:
        initial = snapshot(page)
        # Keyboard selection and Escape must preserve focus and committed state.
        cell(page, 0).press("Enter")
        expect(cell(page, 0)).to_have_class("cell selected")
        page.keyboard.press("Escape")
        expect(cell(page, 0)).to_be_focused()
        unchanged(page, initial)

        # Escape during a held pointer must also cancel the pending drop.
        a, b = center(cell(page, 0)), center(cell(page, 1))
        page.mouse.move(*a)
        page.mouse.down()
        page.mouse.move(*b)
        page.keyboard.press("Escape")
        page.mouse.up()
        unchanged(page, initial)

        for target, reason in ((2, "одинаковые"), (15, "клетка недоступна")):
            drag(page, 0, target)
            expect(page.locator("#message")).to_contain_text(reason)
            unchanged(page, initial)
        drag(page, 0, None)
        unchanged(page, initial)

        # Update the domain through a keyboard action during a captured drag.
        page.mouse.move(*a)
        page.mouse.down()
        page.locator("#generate").press("Enter")
        expect(page.locator("#energy")).to_have_text("7")
        generated = snapshot(page)
        assert generated["revision"] == initial["revision"] + 1
        page.mouse.move(*b)
        page.mouse.up()
        expect(page.locator("#message")).to_contain_text("Поле изменилось")
        unchanged(page, generated)

        # A tap started on an empty cell cannot select an item generated
        # there while the pointer is still held (the stale tap's revision).
        page.mouse.move(*center(cell(page, 4)))
        page.mouse.down()
        page.locator("#generate").press("Enter")
        expect(page.locator("#energy")).to_have_text("6")
        generated = snapshot(page)
        assert generated["revision"] == initial["revision"] + 2
        assert generated["board"][4] is not None
        page.mouse.up()
        expect(page.locator("#message")).to_contain_text("Поле изменилось")
        unchanged(page, generated)

        # An ordinary keyboard merge must still work.
        cell(page, 0).press("Enter")
        cell(page, 1).press("Space")
        expect(cell(page, 1)).to_have_attribute("aria-label", "2: Чашка чая")
        merged = snapshot(page)
        assert merged["revision"] == generated["revision"] + 1
        unchanged(page, merged)
        page.reload()
        page.wait_for_function("window.rendererSpike?.mode === 'board'")
        unchanged(page, merged)


def touch_input(browser, url, renderer):
    with open_board(browser, url, renderer, touch=True) as page:
        initial = snapshot(page)
        drag(page, 0, 1, touch=True, cancel=True)
        unchanged(page, initial)

        # A secondary finger landing and lifting on the board sends a native
        # lostpointercapture for that finger. The active primary drag must survive.
        cdp = page.context.new_cdp_session(page)
        page.evaluate("""() => {
            window.pointerLog = [];
            for (const type of ['pointerdown', 'pointerup', 'lostpointercapture'])
                document.getElementById('board').addEventListener(type, e =>
                    window.pointerLog.push([type, e.pointerId]));
        }""")
        def point(i, identity):
            x, y = center(cell(page, i))
            return {"x": x, "y": y, "id": identity}
        a, b, c = point(0, 0), point(1, 0), point(4, 1)
        def send(kind, points):
            cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": points})
        try:
            send("touchStart", [a])
            send("touchStart", [a, c])
            send("touchEnd", [c])
            send("touchMove", [b])
            send("touchEnd", [])
            events = page.evaluate("window.pointerLog")
            down = [pid for kind, pid in events if kind == "pointerdown"]
            assert len(down) == 2 and down[0] != down[1], events
            assert ["lostpointercapture", down[1]] in events, events
        finally:
            cdp.detach()
        expect(cell(page, 1)).to_have_attribute("aria-label", "2: Чашка чая")
        merged = snapshot(page)
        assert merged["revision"] == initial["revision"] + 1
        unchanged(page, merged)


def main():
    with serve() as url, sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        try:
            print(f"Chromium {browser.version}", flush=True)
            for renderer in ("dom", "phaser", "pixi"):
                keyboard_and_mouse(browser, url, renderer)
                touch_input(browser, url, renderer)
                print(f"PASS {renderer}: Escape, invalid/outside drops, stale revision, keyboard merge, touch cancellation and concurrent pointer identities", flush=True)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
