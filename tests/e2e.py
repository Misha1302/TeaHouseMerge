"""Exercise the built game and its actual IndexedDB in local Chromium."""

import os
import selectors
import subprocess
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

OUT = Path(os.environ.get("EVIDENCE_DIR", "evidence"))
CLOCK = datetime(2026, 1, 1, tzinfo=timezone.utc)
VIEWPORTS = [(360, 800, False), (390, 844, True), (430, 932, False), (768, 1024, False)]


@contextmanager
def serve():
    with subprocess.Popen(
        ["node", "scripts/serve.mjs"],
        env={**os.environ, "PORT": "0"},
        stdout=subprocess.PIPE,
        text=True,
    ) as server:
        try:
            with selectors.DefaultSelector() as selector:
                selector.register(server.stdout, selectors.EVENT_READ)
                if not selector.select(timeout=10):
                    raise RuntimeError("The test server did not start")
                url = server.stdout.readline().strip()
            if not url.startswith("http://127.0.0.1:"):
                raise RuntimeError(f"The test server did not provide its address: {url!r}")
            print(f"Testing {url}", flush=True)
            yield url
        finally:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()


@contextmanager
def game(browser, width=390, height=844, touch=False, *, virtual_timers=False, record_video=False):
    context = browser.new_context(
        viewport={"width": width, "height": height},
        device_scale_factor=1,
        has_touch=touch,
        is_mobile=touch,
        reduced_motion="reduce",
        **({"record_video_dir": str(OUT / "campaign-video"), "record_video_size": {"width": width, "height": height}} if record_video else {}),
    )
    errors = []

    def watch(page):
        page.on("pageerror", lambda error: errors.append(str(error)))

    context.on("page", watch)
    try:
        page = context.new_page()
        if virtual_timers:
            page.clock.install(time=CLOCK)
            page.clock.pause_at(CLOCK + timedelta(seconds=1))
        else:
            page.clock.set_fixed_time(CLOCK)
        yield page
        assert not errors, errors
    finally:
        context.close()


def cell(page, index):
    return page.locator(f'[data-cell="{index}"]')


def label(page, index, name):
    expect(cell(page, index)).to_have_attribute("aria-label", f"{index + 1}: {name}")


def energy(page, value):
    expect(page.locator("#energy")).to_have_text(str(value))


def coins(page, value):
    expect(page.locator("#coins")).to_have_text(str(value))


def board(page):
    return page.locator("[data-cell]").evaluate_all(
        'cells => cells.map(cell => cell.getAttribute("aria-label"))'
    )


def center(target):
    rect = target.bounding_box()
    assert rect is not None, f"{target} is not visible"
    return rect["x"] + rect["width"] / 2, rect["y"] + rect["height"] / 2


def drag(page, source, target, touch=False, cancel=False):
    ax, ay = center(cell(page, source))
    bx, by = center(cell(page, target)) if target is not None else (4, ay)
    if touch:
        cdp = page.context.new_cdp_session(page)
        try:
            events = [
                ("touchStart", [{"x": ax, "y": ay}]),
                ("touchMove", [{"x": bx, "y": by}]),
                ("touchCancel" if cancel else "touchEnd", []),
            ]
            for kind, points in events:
                cdp.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": points})
        finally:
            cdp.detach()
    else:
        page.mouse.move(ax, ay)
        page.mouse.down()
        page.mouse.move(bx, by, steps=6)
        page.mouse.up()


def stored_progress(page, replacement=None, database="teahouse-spike"):
    """Use actual storage to seed migration/corruption fixtures and read their results."""
    return page.evaluate(
        """({replacement,database}) => new Promise((resolve, reject) => {
            const open = indexedDB.open(database, 1);
            open.onerror = () => reject(open.error);
            open.onsuccess = () => {
                const db = open.result;
                const transaction = db.transaction('progress', replacement ? 'readwrite' : 'readonly');
                const store = transaction.objectStore('progress');
                const request = replacement ? store.put(replacement, 'main') : store.get('main');
                transaction.oncomplete = () => {
                    db.close();
                    resolve(request.result);
                };
                transaction.onabort = () => {
                    db.close();
                    reject(transaction.error);
                };
            };
        })""",
        {"replacement": replacement, "database": database},
    )


def first_order(browser, url, width, height, touch):
    with game(browser, width, height, touch) as page:
        page.goto(url)
        energy(page, 8)
        coins(page, 0)
        label(page, 0, "Чайный лист")
        expect(page.locator("#order")).to_be_disabled()
        expect(page.locator("#order-state")).to_have_text("Нужна чашка чая")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        for target in page.locator("button:not(:disabled)").all():
            rect = target.bounding_box()
            assert rect and min(rect["width"], rect["height"]) >= 44, target
            expect(target).to_be_in_viewport(ratio=1)
        prefix = OUT / f"{width}x{height}"
        page.screenshot(path=f"{prefix}-initial.png", full_page=True)

        initial = board(page)
        drag(page, 0, 2, touch)
        expect(page.locator("#message")).to_contain_text("одинаковые")
        assert board(page) == initial
        drag(page, 0, 15, touch)
        expect(page.locator("#message")).to_contain_text("клетка недоступна")
        assert board(page) == initial
        if touch:
            drag(page, 0, 1, touch=True, cancel=True)
        else:
            drag(page, 0, None)
        assert board(page) == initial
        energy(page, 8)

        drag(page, 0, 1, touch)
        label(page, 0, "Пусто")
        label(page, 1, "Чашка чая")
        expect(page.locator("#order-state")).to_have_text("Готов к выдаче")
        page.locator("#generate").click()
        energy(page, 7)
        label(page, 0, "Чайный лист")
        page.locator("#order").click()
        coins(page, 12)
        label(page, 1, "Пусто")
        expect(page.locator("#order")).to_be_disabled()
        expect(page.locator("#message")).to_have_text("Заказ выполнен. +12 монет")
        completed = board(page)
        page.screenshot(path=f"{prefix}-completed.png", full_page=True)
        page.reload()
        coins(page, 12)
        energy(page, 7)
        expect(page.locator("#order-state")).to_have_text("Выполнен")
        expect(page.locator("#order")).to_be_disabled()
        assert board(page) == completed
    print(f"PASS {width}x{height} {'touch' if touch else 'mouse'} first order and reload", flush=True)


def overlapping_actions(browser, url):
    with game(browser) as page:
        page.goto(url)
        energy(page, 8)
        other = page.context.new_page()
        other.clock.set_fixed_time(CLOCK)
        other.goto(url)
        energy(other, 8)

        page.locator("#generate").click()
        energy(page, 7)
        other.locator("#generate").click()
        expect(other.locator("#message")).to_contain_text("Не удалось сохранить")
        expect(other.locator("#generate")).to_be_disabled()
        expect(other.locator("#board")).to_have_attribute("inert", "")
        energy(other, 8)
        other.reload()
        energy(other, 7)
        assert board(other) == board(page)
        print("PASS multi-tab CAS and explicit recovery", flush=True)

        page.locator("#generate").evaluate("button => { button.click(); button.click(); }")
        energy(page, 6)
        page.reload()
        energy(page, 6)
        assert stored_progress(page)["revision"] == 2
        print("PASS overlapping actions deducted energy once", flush=True)


def keyboard_and_selection(browser, url):
    with game(browser) as page:
        page.goto(url)
        energy(page, 8)
        initial = board(page)

        cell(page, 0).focus()
        page.keyboard.press("Enter")
        expect(cell(page, 0)).to_have_class("cell selected")
        page.keyboard.press("Escape")
        expect(cell(page, 0)).to_be_focused()
        expect(page.locator(".cell.selected")).to_have_count(0)
        assert board(page) == initial

        page.keyboard.press("Enter")
        drag(page, 0, 2)
        expect(page.locator("#message")).to_contain_text("одинаковые")
        expect(page.locator(".cell.selected")).to_have_count(0)
        assert board(page) == initial

        cell(page, 0).focus()
        page.keyboard.press("Enter")
        page.keyboard.press("Tab")
        expect(cell(page, 1)).to_be_focused()
        page.keyboard.press("Space")
        label(page, 1, "Чашка чая")
        label(page, 0, "Пусто")
        expect(cell(page, 1)).to_be_focused()
    print("PASS keyboard selection, Escape, invalid drag and merge", flush=True)


def energy_deadline(browser, url):
    with game(browser, virtual_timers=True) as page:
        page.goto(url)
        energy(page, 8)
        generate = page.locator("#generate")
        # Invoke the button without advancing the paused animation frames.
        generate.press("Enter")
        energy(page, 7)
        spent = stored_progress(page)
        assert spent["deadline"] - spent["clock"] == 30_000

        page.clock.fast_forward(29_999)
        energy(page, 7)
        assert stored_progress(page) == spent
        page.clock.fast_forward(1)
        energy(page, 8)
        recovered = stored_progress(page)
        assert recovered == {
            **spent, "revision": spent["revision"] + 1,
            "energy": 8, "clock": spent["deadline"], "deadline": None,
        }

        generate.press("Enter")
        energy(page, 7)
        before_reload = stored_progress(page)
        # Simulate the app reopening after real time passed while its timers could not run.
        reopened_at = before_reload["deadline"] + 1
        page.clock.set_system_time(datetime.fromtimestamp(reopened_at / 1_000, timezone.utc))
        page.reload()
        energy(page, 8)
        after_reload = stored_progress(page)
        assert after_reload == {
            **before_reload, "revision": before_reload["revision"] + 1,
            "energy": 8, "clock": reopened_at, "deadline": None,
        }
        page.reload()
        energy(page, 8)
        assert stored_progress(page) == after_reload
    print("PASS exact energy deadline and reload recovery without duplicate credit", flush=True)


def storage_recovery(browser, url):
    with game(browser) as page:
        page.goto(url)
        energy(page, 8)
        drag(page, 0, 1)
        label(page, 1, "Чашка чая")
        page.locator("#order").click()
        coins(page, 12)
        original = stored_progress(page)
        assert original["schema"] == 1

        stored_progress(page, {**original, "schema": 0})
        page.reload()
        coins(page, 12)
        expect(page.locator("#order-state")).to_have_text("Выполнен")
        assert stored_progress(page) == original
        print("PASS real IndexedDB v0 migration preserved completed order", flush=True)

        damaged = {**original, "energy": -1}
        stored_progress(page, damaged)
        page.reload()
        expect(page.locator("#message")).to_contain_text("Сохранение недоступно или повреждено")
        expect(page.locator("#app")).to_have_attribute("inert", "")
        expect(page.locator("#generate")).to_be_disabled()
        assert stored_progress(page) == damaged
        print("PASS corrupt IndexedDB progress blocked without overwrite", flush=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with serve() as url, sync_playwright() as playwright:
        executable = os.getenv("CHROMIUM_PATH")
        launch = {"executable_path": executable} if executable else {}
        browser = playwright.chromium.launch(**launch)
        try:
            print(f"Chromium {browser.version} ({executable or 'Playwright managed'})", flush=True)
            url = url + "/fixture.html"
            for width, height, touch in VIEWPORTS:
                first_order(browser, url, width, height, touch)
            overlapping_actions(browser, url)
            keyboard_and_selection(browser, url)
            storage_recovery(browser, url)
            energy_deadline(browser, url)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
