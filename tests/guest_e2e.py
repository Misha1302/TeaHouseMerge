"""Play the added guests through real UI actions, including a genuinely played old save.

No reducer imports and no hand-written save state: the legacy record is produced by
playing the first six orders with visible items and real buttons, then its content
version is relabelled the way an older build would have stored it.
"""
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from e2e import serve, game, cell, drag, energy, coins, stored_progress, OUT

DATABASE = "teahouse-garden"
PREDECESSOR = {"cup": "leaf", "pot": "cup", "tea-tray": "pot", "tea-set": "tea-tray",
               "dough": "flour", "bun": "dough", "pastry": "bun", "cake": "pastry"}


class Player:
    """A visible-state player policy: only item kinds on screen and real controls."""

    def __init__(self, page, touch):
        self.page, self.touch = page, touch

    def locations(self, kind):
        return [int(x) for x in self.page.locator(
            f'#board [data-kind="{kind}"]').evaluate_all("nodes=>nodes.map(x=>x.dataset.cell)")]

    def spawn(self, kind):
        before = int(self.page.locator("#energy").inner_text())
        if before == 0:
            self.page.clock.fast_forward(1_800_000)
            energy(self.page, 60)
            before = 60
        button = self.page.locator("#generate-secondary" if kind == "flour" else "#generate")
        # A dispatch that lands while the previous save is committing returns BUSY and
        # spends nothing, so wait for the committed counter instead of assuming the click.
        for _ in range(40):
            if int(self.page.locator("#energy").inner_text()) == before - 1:
                return
            button.tap() if self.touch else button.click()
            self.page.wait_for_timeout(60)
        raise AssertionError(f"energy did not drop from {before} after generate of {kind}")

    def merge_pair(self, kind):
        expected = next(k for k, v in PREDECESSOR.items() if v == kind)
        for _ in range(10):
            a, b = self.locations(kind)[:2]
            if a is None or b is None:
                break
            drag(self.page, a, b, touch=self.touch)
            for _ in range(20):
                if cell(self.page, b).get_attribute("data-kind") == expected:
                    return
                self.page.wait_for_timeout(60)
        raise AssertionError(f"{kind} did not merge into {expected}")

    def build_one(self, kind):
        if kind not in PREDECESSOR:
            before = len(self.locations(kind))
            while len(self.locations(kind)) == before:
                self.spawn(kind)
            return
        prior = PREDECESSOR[kind]
        while len(self.locations(prior)) < 2:
            self.build_one(prior)
        self.merge_pair(prior)

    def ensure(self, kind):
        while not self.locations(kind):
            self.build_one(kind)

    def serve(self, kinds, reward, balance):
        for kind in kinds:
            self.ensure(kind)
        expect(self.page.locator("#order")).to_be_enabled()
        submit = self.page.locator("#order")
        submit.tap() if self.touch else submit.click()
        for _ in range(40):
            if self.page.locator("#coins").inner_text() == str(balance + reward):
                break
            self.page.wait_for_timeout(60)
        balance += reward
        coins(self.page, balance)
        return balance

    def repair(self, n, balance):
        costs = {1: 12, 3: 36, 5: 60}
        if n not in costs:
            return balance
        tab = self.page.locator("#tab-room")
        tab.tap() if self.touch else tab.click()
        expect(self.page.locator("#repair")).to_be_enabled()
        button = self.page.locator("#repair")
        button.tap() if self.touch else button.click()
        for _ in range(40):
            if self.page.locator("#coins").inner_text() == str(balance - costs[n]):
                break
            self.page.wait_for_timeout(60)
        balance -= costs[n]
        coins(self.page, balance)
        # Dialogue length is content-owned; advance until the control retires itself.
        for _ in range(8):
            button = self.page.locator("#next-dialogue")
            if not button.is_visible() or button.is_disabled():
                break
            try:
                button.tap(timeout=2000) if self.touch else button.click(timeout=2000)
            except Exception:
                break
        self.page.locator("#tab-board").tap() if self.touch else self.page.locator("#tab-board").click()
        return balance


CHAPTER = [(["cup"], 12), (["bun"], 18), (["pot", "dough"], 24),
           (["tea-tray", "pastry"], 36), (["tea-set", "cake"], 60), (["cup", "bun"], 20)]


def first_client(browser, url, touch=True):
    """A new player: who arrives, what is asked, refusal, one reward, the reaction."""
    width, height = (390, 844) if touch else (1024, 800)
    tag = f"{width}-touch" if touch else f"{width}-mouse"
    with game(browser, width, height, touch, record_video=True) as page:
        page.goto(url)
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        coins(page, 0)
        # Who is asking: name, portrait and the reason for the visit are visible together.
        expect(page.locator("#order-guest")).to_have_text("Мэй")
        expect(page.locator("#order-name")).to_have_text("Чай для Мэй")
        expect(page.locator("#order-speech")).to_contain_text("после долгой дороги")
        expect(page.locator("#order-portrait")).to_have_attribute("data-portrait", "host.webp")
        assert page.evaluate("getComputedStyle(document.querySelector('#order-portrait')).backgroundImage")
        expect(page.locator("#guest-reaction")).to_be_hidden()
        # Refusal while the items are missing: the control is unavailable and nothing moves.
        expect(page.locator("#order")).to_be_disabled()
        expect(page.locator("#order-state")).to_have_text("Подготовьте заказ")
        initial = [cell(page, i).get_attribute("aria-label") for i in range(36)]
        page.locator("#order").click(force=True)
        expect(page.locator("#guest-reaction")).to_be_hidden()
        coins(page, 0)
        assert [cell(page, i).get_attribute("aria-label") for i in range(36)] == initial
        # A wrong pair is refused with its own reason and leaves the board intact.
        drag(page, 0, 2, touch=touch)
        expect(page.locator("#message")).to_contain_text("одинаковые")
        assert [cell(page, i).get_attribute("aria-label") for i in range(36)] == initial
        page.screenshot(path=str(OUT / f"guests-may-request-{tag}.png"), full_page=True)
        # The real merge, then the order.
        drag(page, 0, 1, touch=touch)
        expect(cell(page, 1)).to_have_attribute("data-kind", "cup")
        expect(page.locator("#order")).to_be_enabled()
        expect(page.locator("#order-state")).to_have_text("Готов к выдаче")
        page.locator("#order").tap() if touch else page.locator("#order").click()
        coins(page, 12)
        # Exactly one reward and the reacting guest is the one who asked.
        expect(page.locator("#guest-reaction")).to_be_visible()
        expect(page.locator("#reaction-guest")).to_have_text("Мэй")
        expect(page.locator("#reaction-text")).to_have_text("Тот самый вкус. Теперь я дома.")
        # The amount is stated exactly once, by the system message, never inside the speech.
        expect(page.locator("#reaction-text")).not_to_contain_text("+12")
        expect(page.locator("#message")).to_contain_text("Заказ выполнен. +12 монет")
        page.screenshot(path=str(OUT / f"guests-may-reaction-{tag}.png"), full_page=True)
        # Exactly one payment was committed (the next guest's bun is already on the board,
        # so the button being enabled again is legitimate, not a duplicate payout).
        assert stored_progress(page, database=DATABASE)["progress"]["orders"] == 1
        coins(page, 12)
        expect(page.locator("#order-guest")).to_have_text("Хан")
        expect(page.locator("#order-portrait")).to_have_attribute("data-portrait", "han.webp")
        expect(page.locator("#order-speech")).to_contain_text("Печь в мастерской")
        page.screenshot(path=str(OUT / f"guests-han-request-{tag}.png"), full_page=True)
        print("PASS new client Мэй: reason, refusal, one reward, reaction, next guest Хан", flush=True)


def to_chapter_end(browser, url):
    """Play the six original orders with real controls and capture the played record."""
    with game(browser, 390, 844, True, virtual_timers=True) as page:
        page.goto(url)
        energy(page, 60)
        player = Player(page, True)
        balance = 0
        seen = []
        for n, (kinds, reward) in enumerate(CHAPTER, 1):
            seen.append((page.locator("#order-guest").text_content(),
                         page.locator("#order-portrait").get_attribute("data-portrait")))
            balance = player.serve(kinds, reward, balance)
            balance = player.repair(n, balance)
        assert seen == [("Мэй", "host.webp"), ("Хан", "han.webp"), ("Мэй", "host.webp"),
                        ("Линь", "lin.webp"), ("Хан", "han.webp"), ("Линь", "lin.webp")], seen
        coins(page, 62)
        recorded = stored_progress(page, database=DATABASE)
        # Both lines of the last repair were advanced to the end by the player policy.
        assert recorded["progress"] == {"orders": 6, "repairs": 3, "line": 2}, recorded["progress"]
        assert recorded["orderDone"] is False
        # Relabelling the same played record as the previous content version is exactly what
        # an older build wrote: no field is invented, nothing is granted.
        legacy = {**recorded, "content": "garden-3", "orderDone": True}
        stored_progress(page, legacy, database=DATABASE)
        page.reload()
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        migrated = stored_progress(page, database=DATABASE)
        assert migrated["content"] == "garden-5", migrated["content"]
        assert migrated["orderDone"] is False
        for field in ("board", "nextId", "energy", "coins", "rng", "clock", "deadline",
                      "progress", "pantry", "discovery", "decor"):
            assert migrated.get(field) == legacy.get(field), field
        coins(page, 62)
        assert page.locator(".cell.locked").count() == 0
        print("PASS played six-order save relabelled as garden-3 reopens on garden-5 with progress intact", flush=True)
        return migrated


def added_clients(browser, url):
    """Old player meets the two new clients; the second request comes from the first one."""
    with game(browser, 390, 844, True, virtual_timers=True, record_video=True) as page:
        page.goto(url)
        energy(page, 60)
        player = Player(page, True)
        balance = 0
        for n, (kinds, reward) in enumerate(CHAPTER, 1):
            balance = player.serve(kinds, reward, balance)
            balance = player.repair(n, balance)
        recorded = stored_progress(page, database=DATABASE)
        stored_progress(page, {**recorded, "content": "garden-3", "orderDone": True}, database=DATABASE)
        page.reload()
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        # The new arrival is announced with her own reason to be here.
        expect(page.locator("#order-guest")).to_have_text("Юнь")
        expect(page.locator("#order-name")).to_have_text("Настой для путников")
        expect(page.locator("#order-speech")).to_contain_text("из деревни за рекой")
        expect(page.locator("#order-portrait")).to_have_attribute("data-portrait", "yun.svg")
        # The portrait is a real loaded image reference, not just a data attribute.
        assert page.evaluate(
            "getComputedStyle(document.querySelector('#order-portrait')).backgroundImage")
        page.screenshot(path=str(OUT / "guests-yun-request.png"), full_page=True)
        balance = player.serve(["cup", "dough"], 28, 62)
        expect(page.locator("#reaction-guest")).to_have_text("Юнь")
        expect(page.locator("#reaction-text")).to_contain_text("вернусь")
        page.screenshot(path=str(OUT / "guests-yun-reaction.png"), full_page=True)
        # Second new client, different silhouette and a different kind of request.
        expect(page.locator("#order-guest")).to_have_text("Бо")
        expect(page.locator("#order-name")).to_have_text("Партия для лодочников")
        expect(page.locator("#order-speech")).to_contain_text("Команда ждёт на пристани")
        expect(page.locator("#order-portrait")).to_have_attribute("data-portrait", "bo.svg")
        page.screenshot(path=str(OUT / "guests-bo-request.png"), full_page=True)
        # Restart while the request is still active: same guest, same request, same coins.
        page.reload()
        coins(page, balance)
        expect(page.locator("#order-guest")).to_have_text("Бо")
        expect(page.locator("#order-name")).to_have_text("Партия для лодочников")
        assert stored_progress(page, database=DATABASE)["progress"]["orders"] == 7
        balance = player.serve(["bun", "tea-tray"], 46, balance)
        expect(page.locator("#reaction-guest")).to_have_text("Бо")
        # The first new client returns with the continuation she announced.
        expect(page.locator("#order-guest")).to_have_text("Юнь")
        expect(page.locator("#order-name")).to_have_text("Обещанный сбор")
        expect(page.locator("#order-speech")).to_contain_text("Как обещала, я вернулась")
        page.screenshot(path=str(OUT / "guests-yun-return.png"), full_page=True)
        balance = player.serve(["pot", "pastry"], 54, balance)
        expect(page.locator("#reaction-guest")).to_have_text("Юнь")
        expect(page.locator("#reaction-text")).to_contain_text("Праздник состоится")
        coins(page, 190)
        expect(page.locator("#order-name")).to_have_text("Все заказы выполнены")
        expect(page.locator("#order")).to_be_disabled()
        page.screenshot(path=str(OUT / "guests-chapter-complete.png"), full_page=True)
        page.reload()
        coins(page, 190)
        print("PASS added clients Юнь and Бо: own requests, restart mid-request, returning continuation", flush=True)


def narrow_text(browser, url):
    """320 px and enlarged text: the longer guest speech must not overflow.

    Chromium has no text-only zoom API, so text is enlarged by a diagnostic CSS injection
    that multiplies each order-panel computed font size by 1.5. This is a layout probe, not
    a system accessibility test on a phone.
    """
    with game(browser, 320, 740, True) as page:
        page.goto(url)
        expect(page.locator("#order-speech")).to_contain_text("после долгой дороги")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.screenshot(path=str(OUT / "guests-320-normal.png"), full_page=True)
        page.evaluate("""() => {
            for (const el of document.querySelectorAll('#board-view .order-panel *')) {
                if (!el.textContent.trim()) continue;
                const size = parseFloat(getComputedStyle(el).fontSize);
                el.style.fontSize = (size * 1.5) + 'px';
            }
        }""")
        page.wait_for_timeout(120)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        # The speech must still be a single readable column, not a one-word-per-line sliver.
        speech = page.locator("#order-speech").bounding_box()
        panel = page.locator(".order-panel").bounding_box()
        assert speech and panel and speech["width"] > panel["width"] * 0.8, (speech, panel)
        scale = page.evaluate("parseFloat(getComputedStyle(document.querySelector('#order-speech')).fontSize)") / 13
        assert scale > 1.4, scale
        page.screenshot(path=str(OUT / "guests-320-text150.png"), full_page=True)
        print(f"PASS 320 px and enlarged text: guest speech spans "
              f"{speech['width'] / panel['width']:.0%} of the panel with no horizontal overflow", flush=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with serve() as url, sync_playwright() as playwright:
        executable = os.getenv("CHROMIUM_PATH")
        launch = {"executable_path": executable} if executable else {}
        browser = playwright.chromium.launch(**launch)
        try:
            first_client(browser, url)
            first_client(browser, url, touch=False)
            to_chapter_end(browser, url)
            added_clients(browser, url)
            narrow_text(browser, url)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
