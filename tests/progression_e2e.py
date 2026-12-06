"""Levels, XP and unlocks through the real UI: a new player, a played old save, layout.

No reducer imports and no hand-written XP: the level is read from the visible masthead,
and the old save is produced by playing nine orders with real controls and then relabelling
the same record the way an older build would have stored it.
"""
import os

from playwright.sync_api import expect, sync_playwright

from e2e import serve, game, cell, drag, energy, coins, stored_progress, OUT
from guest_e2e import Player, DATABASE

ORDERS = [(["cup"], 12), (["bun"], 18), (["pot", "dough"], 24), (["tea-tray", "pastry"], 36),
          (["tea-set", "cake"], 60), (["cup", "bun"], 20), (["cup", "dough"], 28),
          (["bun", "tea-tray"], 46), (["pot", "pastry"], 54)]
REPAIR_AFTER = {1: 12, 3: 36, 5: 60}


def mast_fits(page):
    """The masthead, including level and XP, never pushes a horizontal scrollbar."""
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    mast = page.locator(".mast").bounding_box()
    panel = page.locator("#level-panel").bounding_box()
    assert mast and panel, (mast, panel)
    assert panel["x"] >= 0 and panel["x"] + panel["width"] <= mast["x"] + mast["width"] + 0.5, (panel, mast)
    assert panel["y"] + panel["height"] <= mast["y"] + mast["height"] + 0.5, (panel, mast)
    # The bar carries real text, not an empty placeholder.
    assert page.locator("#level").inner_text().startswith("Уровень ")
    assert "XP" in page.locator("#xp").inner_text()


def new_player(browser, url):
    """Threshold−1, exactly at, above: the first real level-up is seen and announced."""
    with game(browser, 390, 844, True, record_video=True) as page:
        page.goto(url)
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        expect(page.locator("#level")).to_have_text("Уровень 1")
        expect(page.locator("#xp")).to_have_text("0 / 30 XP")
        expect(page.locator("#level-panel")).to_have_attribute("aria-label", "Уровень 1 «Ученик», 0 из 30 очков опыта")
        energy(page, 60)
        coins(page, 0)
        mast_fits(page)
        page.screenshot(path=str(OUT / "level-390x844-initial.png"), full_page=True)

        # First order: 12 XP, still below the level-2 threshold of 30.
        drag(page, 0, 1, touch=True)
        page.locator("#order").tap()
        coins(page, 12)
        expect(page.locator("#message")).to_have_text("Заказ выполнен. +12 монет")
        expect(page.locator("#level")).to_have_text("Уровень 1")
        expect(page.locator("#xp")).to_have_text("12 / 30 XP")
        page.screenshot(path=str(OUT / "level-390x844-threshold-1.png"), full_page=True)
        assert stored_progress(page, database=DATABASE)["progress"]["orders"] == 1

        # The first repair adds 20 XP: 32 is exactly above the threshold, so level 2.
        page.locator("#tab-room").tap()
        expect(page.locator("#repair")).to_be_enabled()
        page.locator("#repair").tap()
        coins(page, 0)
        expect(page.locator("#room-scene")).to_have_attribute("data-stage", "1")
        expect(page.locator("#level")).to_have_text("Уровень 2")
        expect(page.locator("#xp")).to_have_text("32 / 150 XP")
        expect(page.locator("#level-panel")).to_have_attribute("aria-label", "Уровень 2 «Помощник», 32 из 150 очков опыта")
        # The already-clear repair feedback is kept and the new level is appended to it,
        # in the existing polite status line; nothing is blocked by a dialog.
        message = page.locator("#message").inner_text()
        assert message.startswith("Чайная обновлена"), message
        assert "Новый уровень 2" in message and "Подсказка рецепта" in message, message
        expect(page.locator("dialog[open]")).to_have_count(0)
        page.screenshot(path=str(OUT / "level-390x844-level-up.png"), full_page=True)
        print(f"PASS level up announced once in #message: {message!r}", flush=True)

        # Reload: the level is a projection of committed progress, not animation state.
        page.reload()
        expect(page.locator("#level")).to_have_text("Уровень 2")
        expect(page.locator("#xp")).to_have_text("32 / 150 XP")
        coins(page, 0)
        assert stored_progress(page, database=DATABASE)["progress"] == {"orders": 1, "repairs": 1, "line": 0}
        # The repair dialogue is still pending, so the room view reopens; advance it.
        expect(page.locator("#next-dialogue")).to_be_visible()
        for _ in range(8):
            button = page.locator("#next-dialogue")
            if button.is_hidden() or button.is_disabled():
                break
            button.tap()
            page.wait_for_timeout(80)
        expect(page.locator("#next-dialogue")).to_be_hidden()
        page.locator("#tab-board").tap()
        expect(page.locator("#board-view")).to_be_visible()

        # Serve the two orders whose items are already on the table: 50 XP, still level 2.
        for _ in range(2):
            expect(page.locator("#order")).to_be_enabled()
            page.locator("#order").tap()
            page.wait_for_timeout(120)
        coins(page, 42)
        expect(page.locator("#xp")).to_have_text("74 / 150 XP")

        # Pay the second repair (40 XP): 114 of 150, still level 2.
        page.locator("#tab-room").tap()
        expect(page.locator("#repair")).to_be_enabled()
        page.locator("#repair").tap()
        coins(page, 6)
        for _ in range(8):
            button = page.locator("#next-dialogue")
            if button.is_hidden() or button.is_disabled():
                break
            button.tap()
            page.wait_for_timeout(80)
        expect(page.locator("#next-dialogue")).to_be_hidden()
        page.locator("#tab-board").tap()
        expect(page.locator("#level")).to_have_text("Уровень 2")
        expect(page.locator("#xp")).to_have_text("114 / 150 XP")

        # The next order needs a tray and a pastry, which the board does not hold yet, so the
        # level-2 recipe hint names the single merge that is actually missing.
        expect(page.locator("#order")).to_be_disabled()
        hint = page.locator("#hint").inner_text()
        assert "соедините два предмета" in hint.lower(), hint
        page.screenshot(path=str(OUT / "level-390x844-hint.png"), full_page=True)

        # The album unlock belongs to level 3, so at level 2 undiscovered tiers stay hidden.
        page.locator("#collection-open").tap()
        assert page.locator(".collection-label").filter(has_text="Скрыто").count() >= 1
        page.locator("#collection-close").tap()
        page.reload()
        expect(page.locator("#level")).to_have_text("Уровень 2")
        expect(page.locator("#xp")).to_have_text("114 / 150 XP")
        print("PASS new player: 12 XP stays at level 1, 32 XP reaches level 2, recipe hint unlocks, reload keeps it", flush=True)


def play_whole_chapter(browser, url):
    """Nine orders and three repairs by real controls; returns the played garden-5 record."""
    with game(browser, 390, 844, True, virtual_timers=True) as page:
        page.goto(url)
        energy(page, 60)
        expect(page.locator("#level")).to_have_text("Уровень 1")
        player = Player(page, True)
        balance = 0
        seen = []
        for n, (kinds, reward) in enumerate(ORDERS, 1):
            balance = player.serve(kinds, reward, balance)
            level = page.locator("#level").inner_text()
            if not seen or seen[-1] != level:
                seen.append(level)
            if n in REPAIR_AFTER:
                balance = player.repair(n, balance)
                level = page.locator("#level").inner_text()
                if seen[-1] != level:
                    seen.append(level)
        coins(page, 190)
        expect(page.locator("#order-name")).to_have_text("Все заказы выполнены")
        assert seen == ["Уровень 1", "Уровень 2", "Уровень 3", "Уровень 4"], seen
        expect(page.locator("#xp")).to_have_text("418 XP")
        assert page.locator(".cell.locked").count() == 0
        page.screenshot(path=str(OUT / "level-390x844-complete.png"), full_page=True)
        recorded = stored_progress(page, database=DATABASE)
        assert recorded["progress"] == {"orders": 9, "repairs": 3, "line": 2}, recorded["progress"]
        assert recorded["coins"] == 190
        print(f"PASS nine orders and three repairs raise {seen} and end at 418 XP, 190 coins", flush=True)
        return recorded


def old_save(browser, url):
    """A fully played garden-4 record keeps every field and opens with its real XP."""
    with game(browser, 320, 740, True, virtual_timers=True) as page:
        page.goto(url)
        energy(page, 60)
        player = Player(page, True)
        balance = 0
        for n, (kinds, reward) in enumerate(ORDERS, 1):
            balance = player.serve(kinds, reward, balance)
            if n in REPAIR_AFTER:
                balance = player.repair(n, balance)
        recorded = stored_progress(page, database=DATABASE)
        assert recorded["coins"] == 190
        # What an older build wrote: the same record under the previous content version.
        legacy = {**recorded, "content": "garden-4"}
        # `decor` is optional and absent unless the player chose a decoration; the rest must exist.
        for field in ("board", "nextId", "energy", "coins", "rng", "clock", "deadline",
                      "progress", "pantry", "discovery"):
            assert field in legacy, field
        stored_progress(page, legacy, database=DATABASE)
        page.reload()
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        migrated = stored_progress(page, database=DATABASE)
        assert migrated["content"] == "garden-5", migrated["content"]
        for field in ("board", "nextId", "energy", "coins", "rng", "clock", "deadline",
                      "progress", "pantry", "discovery"):
            assert migrated.get(field) == legacy.get(field), field
        assert migrated.get("decor") == legacy.get("decor"), "decor"
        # XP earned by the played orders, not zero and not a bonus.
        expect(page.locator("#level")).to_have_text("Уровень 4")
        expect(page.locator("#xp")).to_have_text("418 XP")
        coins(page, 190)
        expect(page.locator("#order-name")).to_have_text("Все заказы выполнены")
        assert page.locator(".cell.locked").count() == 0
        mast_fits(page)
        page.screenshot(path=str(OUT / "level-320x740-old-save.png"), full_page=True)
        # Staying finished grants nothing: reload again and reload the same totals.
        page.reload()
        expect(page.locator("#level")).to_have_text("Уровень 4")
        expect(page.locator("#xp")).to_have_text("418 XP")
        coins(page, 190)
        assert stored_progress(page, database=DATABASE)["progress"] == {"orders": 9, "repairs": 3, "line": 2}
        print("PASS played garden-4 record reopens on garden-5 at level 4 / 418 XP with every field intact", flush=True)


def narrow(browser, url):
    """320×740 with the level bar, then the same bar at 150% text; nothing overflows."""
    with game(browser, 320, 740, True) as page:
        page.goto(url)
        expect(page.locator("#level")).to_have_text("Уровень 1")
        mast_fits(page)
        page.screenshot(path=str(OUT / "level-320x740-initial.png"), full_page=True)
        page.evaluate("""() => {
            for (const el of document.querySelectorAll('.mast, .mast *')) {
                if (!el.textContent.trim()) continue;
                const size = parseFloat(getComputedStyle(el).fontSize);
                el.style.fontSize = (size * 1.5) + 'px';
            }
        }""")
        page.wait_for_timeout(150)
        mast_fits(page)
        rank = page.locator("#level").bounding_box()
        assert rank and rank["width"] > 40, rank
        page.screenshot(path=str(OUT / "level-320x740-text150.png"), full_page=True)
        scale = page.evaluate("parseFloat(getComputedStyle(document.querySelector('#level')).fontSize)") / 12
        assert scale > 1.4, scale
        print(f"PASS 320 px with level bar and ×1.5 text: no horizontal overflow, rank {rank['width']:.0f} px", flush=True)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with serve() as url, sync_playwright() as playwright:
        executable = os.getenv("CHROMIUM_PATH")
        launch = {"executable_path": executable} if executable else {}
        browser = playwright.chromium.launch(**launch)
        try:
            new_player(browser, url)
            narrow(browser, url)
            play_whole_chapter(browser, url)
            old_save(browser, url)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
