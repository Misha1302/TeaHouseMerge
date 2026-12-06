"""FR-31 through the real UI: RU/EN switching, persistence, pluralization, fallback, layout.

The catalogs are read from the built bundle, not from the TypeScript sources, so the test
proves what the browser actually loads. Nothing here mutates the progress record: the
language lives in its own preferences database.
"""
import os
import shutil

from playwright.sync_api import expect, sync_playwright

from e2e import serve, game, energy, OUT

GAME_DB = "teahouse-garden"
PREFS_DB = "teahouse-preferences"
CYRILLIC = "[\u0400-\u04FF]"


def read_store(page, database, store, key="main"):
    return page.evaluate(
        """({database,store,key}) => new Promise((resolve, reject) => {
            const open = indexedDB.open(database);
            open.onerror = () => reject(open.error);
            open.onsuccess = () => {
                if (!open.result.objectStoreNames.contains(store)) { open.result.close(); resolve(null); return; }
                const tx = open.result.transaction(store, 'readonly');
                const request = tx.objectStore(store).get(key);
                tx.oncomplete = () => { open.result.close(); resolve(request.result ?? null); };
                tx.onerror = () => { open.result.close(); reject(tx.error); };
            };
        })""",
        {"database": database, "store": store, "key": key},
    )


def write_store(page, database, store, value, key="main"):
    page.evaluate(
        """({database,store,value,key}) => new Promise((resolve, reject) => {
            const open = indexedDB.open(database, 1);
            open.onupgradeneeded = () => { if (!open.result.objectStoreNames.contains(store)) open.result.createObjectStore(store); };
            open.onerror = () => reject(open.error);
            open.onsuccess = () => {
                const tx = open.result.transaction(store, 'readwrite');
                tx.objectStore(store).put(value, key);
                tx.oncomplete = () => { open.result.close(); resolve(true); };
                tx.onerror = () => { open.result.close(); reject(tx.error); };
            };
        })""",
        {"database": database, "store": store, "value": value, "key": key},
    )


def delete_database(page, database):
    page.evaluate(
        """database => new Promise((resolve, reject) => {
            const request = indexedDB.deleteDatabase(database);
            request.onsuccess = () => resolve(true);
            request.onerror = () => reject(request.error);
            request.onblocked = () => resolve(false);
        })""",
        database,
    )


def visible_cyrillic(page):
    """Every visible string, plus the accessible names, in one sweep."""
    return page.evaluate(
        """() => {
            const visible = el => {
                const box = el.getBoundingClientRect();
                if (box.width <= 0 || box.height <= 0) return false;
                const style = getComputedStyle(el);
                return style.visibility !== 'hidden' && style.display !== 'none' && Number(style.opacity) > 0;
            };
            const found = [];
            const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
            for (let node = walker.nextNode(); node; node = walker.nextNode()) {
                const parent = node.parentElement;
                if (!parent || !visible(parent)) continue;
                if (parent.closest('[aria-hidden="true"]')) continue;
                if (/[\\u0400-\\u04FF]/.test(node.nodeValue)) found.push(['text', node.nodeValue.trim()]);
            }
            for (const el of document.querySelectorAll('[aria-label],[title],input[placeholder]')) {
                if (!visible(el)) continue;
                for (const attr of ['aria-label', 'title', 'placeholder']) {
                    const value = el.getAttribute(attr);
                    if (value && /[\\u0400-\\u04FF]/.test(value)) found.push([attr, value]);
                }
            }
            return found;
        }"""
    )


def expected_english(page):
    expect(page.locator("html")).to_have_attribute("lang", "en")
    expect(page.locator("h1")).to_have_text("Tea Garden")
    assert page.title() == "Tea Garden", page.title()
    expect(page.locator("#order-name")).to_have_text("Tea for Mei")
    expect(page.locator("#order-guest")).to_have_text("Mei")
    expect(page.locator("#order-state")).to_have_text("Prepare the order")
    expect(page.locator("#order")).to_have_text("Serve · +12")
    expect(page.locator("#level")).to_have_text("Level 1")
    expect(page.locator("#tab-board")).to_contain_text("Tea table")
    expect(page.locator("#tab-room")).to_contain_text("Tea house")
    expect(page.locator("#settings-open")).to_have_attribute("aria-label", "Settings: language, sound and motion")
    expect(page.locator("#pantry-open")).to_contain_text("Pantry")
    expect(page.locator("#generate")).to_contain_text("Brew tea")
    # The board names are translated, not just the chrome.
    expect(page.locator('[data-cell="0"]')).to_have_attribute("aria-label", "1: Tea leaf")
    expect(page.locator("#order-items [role=img]").first).to_have_attribute("aria-label", "Cup of tea — still to make")


def expected_russian(page):
    expect(page.locator("html")).to_have_attribute("lang", "ru")
    expect(page.locator("h1")).to_have_text("Чайный сад")
    expect(page.locator("#order-name")).to_have_text("Чай для Мэй")
    expect(page.locator("#order-guest")).to_have_text("Мэй")
    expect(page.locator("#level")).to_have_text("Уровень 1")
    expect(page.locator("#settings-open")).to_have_attribute("aria-label", "Настройки: язык, звук и движение")


def open_panel(page):
    page.locator("#settings-open").click()
    expect(page.locator("#settings-dialog")).to_be_visible()


def switch_and_reload(browser, url):
    """RU → EN without reload, the record saved, reload keeps it, clearing progress keeps it."""
    with game(browser, 390, 844, True) as page:
        page.goto(url)
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        expected_russian(page)
        page.screenshot(path=str(OUT / "localization-390x844-ru.png"), full_page=True)
        revision = read_store(page, GAME_DB, "progress")["revision"]

        open_panel(page)
        page.screenshot(path=str(OUT / "localization-390x844-ru-panel.png"), full_page=True)
        page.locator("#settings-lang-en").click()
        # No reload: the same document is retranslated.
        expected_english(page)
        page.screenshot(path=str(OUT / "localization-390x844-en-panel.png"), full_page=True)
        # The language never travels through the progress record.
        progress = read_store(page, GAME_DB, "progress")
        assert progress["revision"] == revision, progress["revision"]
        assert not any(key in progress for key in ("language", "locale", "lang")), list(progress)
        stored = read_store(page, PREFS_DB, "settings")
        assert stored["language"] == "en", stored
        page.locator("#settings-close").click()
        expected_english(page)
        page.screenshot(path=str(OUT / "localization-390x844-en.png"), full_page=True)

        page.reload()
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        expected_english(page)
        assert read_store(page, PREFS_DB, "settings")["language"] == "en"

        # Clearing the progress must not reset the language, and the game starts again in EN.
        delete_database(page, GAME_DB)
        page.reload()
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        energy(page, 60)
        expected_english(page)
        assert read_store(page, PREFS_DB, "settings")["language"] == "en"

        # And back: EN → RU, also without a reload, and the record follows.
        open_panel(page)
        page.locator("#settings-lang-ru").click()
        expected_russian(page)
        assert read_store(page, PREFS_DB, "settings")["language"] == "ru"
        print("PASS language RU→EN without reload, saved apart from progress, survives reload and progress reset", flush=True)


def cyrillic_free_in_english(browser, url):
    """No visible Cyrillic in EN mode, on every screen and in every dialog."""
    with game(browser, 390, 844, True) as page:
        page.goto(url)
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        write_store(page, PREFS_DB, "settings", {"schema": 1, "sound": True, "volume": 70, "motion": "system", "language": "en"})
        page.reload()
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        expected_english(page)
        seen = {"board": visible_cyrillic(page)}
        dialogs = [
            ("pantry", lambda: page.locator("#pantry-open").click(), lambda: page.locator("#pantry-close").click()),
            ("album", lambda: page.locator("#collection-open").click(), lambda: page.locator("#collection-close").click()),
            ("settings", lambda: open_panel(page), lambda: page.locator("#settings-close").click()),
            # The discard dialog needs a selected item, exactly as a player would select one.
            ("discard", lambda: (page.locator('[data-cell="0"]').click(), page.locator("#discard").click()),
             lambda: page.locator("#discard-cancel").click()),
        ]
        for name, open_dialog, close in dialogs:
            open_dialog()
            expect(page.locator("dialog[open]")).to_have_count(1)
            seen[name] = visible_cyrillic(page)
            close()
            expect(page.locator("dialog[open]")).to_have_count(0)
        # The room screen with its dialogue and repair bar.
        page.locator("#tab-room").click()
        expect(page.locator("#room-view")).to_be_visible()
        seen["room"] = visible_cyrillic(page)
        page.screenshot(path=str(OUT / "localization-390x844-en-room.png"), full_page=True)
        report = {name: hits for name, hits in seen.items() if hits}
        assert report == {}, report
        # The Russian mode is the control: the same sweep does find Cyrillic there.
        write_store(page, PREFS_DB, "settings", {"schema": 1, "sound": True, "volume": 70, "motion": "system", "language": "ru"})
        page.reload()
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        assert visible_cyrillic(page), "the Russian control must contain Cyrillic"
        print("PASS no visible Cyrillic in EN on board, room and every dialog; RU control finds it", flush=True)


def catalog_integrity(browser, url):
    """Missing EN keys, fallback and plurals, read from the built bundle the page loads."""
    with game(browser, 390, 844, True) as page:
        page.goto(url)
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        result = page.evaluate(
            """async () => {
                const i18n = await import('/presentation/i18n.js');
                const locale = await import('/content/locales.js');
                const ru = i18n.createTranslator('ru');
                const en = i18n.createTranslator('en');
                const stripped = { ru: { 'probe.key': 'Русская строка' }, en: {} };
                return {
                    missing: i18n.untranslatedKeys(),
                    orphans: locale.orphanKeys(i18n.catalogs, 'en'),
                    fallback: locale.translate(stripped, 'en', 'probe.key'),
                    absent: locale.translate(stripped, 'en', 'probe.absent'),
                    unknownPlaceholder: ru.t('ui.level'),
                    ruCoins: [1, 2, 5].map(n => ru.count('ui.coin', n)),
                    ruXp: [1, 2, 5, 11, 21].map(n => ru.count('ui.xpPoint', n)),
                    enCoins: [1, 2, 5].map(n => en.count('ui.coin', n)),
                    ruOrderLine: [12, 1, 2, 5].map(n => ru.t('ui.feedback.order', { n, coins: ru.count('ui.coin', n) })),
                };
            }"""
        )
        assert result["missing"] == [], result["missing"]
        assert result["orphans"] == [], result["orphans"]
        assert result["fallback"] == "Русская строка", result["fallback"]
        # A key that exists nowhere renders as an empty string, never as `undefined` or the key.
        assert result["absent"] == "", result["absent"]
        assert result["unknownPlaceholder"] == "Уровень {n}", result["unknownPlaceholder"]
        assert result["ruCoins"] == ["монета", "монеты", "монет"], result["ruCoins"]
        assert result["ruXp"] == ["очко опыта", "очка опыта", "очков опыта", "очков опыта", "очко опыта"], result["ruXp"]
        assert result["enCoins"] == ["coin", "coins", "coins"], result["enCoins"]
        assert result["ruOrderLine"] == [
            "Заказ выполнен. +12 монет", "Заказ выполнен. +1 монета",
            "Заказ выполнен. +2 монеты", "Заказ выполнен. +5 монет"], result["ruOrderLine"]
        # The same plural is what the live status line prints after a real order.
        page.locator('[data-cell="0"]').press("Enter")
        page.locator('[data-cell="1"]').press("Enter")
        expect(page.locator("#order")).to_be_enabled()
        page.locator("#order").click()
        expect(page.locator("#message")).to_contain_text("Заказ выполнен. +12 монет")
        expect(page.locator("#reaction-text")).to_have_text("Тот самый вкус. Теперь я дома.")
        print(f"PASS catalogs from the built bundle: 0 missing/orphan EN keys, fallback, plurals {result['ruXp']}", flush=True)


def keyboard_switch(browser, url):
    """Tab to the panel, reach the language switch, Enter switches it, focus stays put."""
    with game(browser, 390, 844, True) as page:
        page.goto(url)
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        page.locator("#settings-open").focus()
        page.keyboard.press("Enter")
        expect(page.locator("#settings-close")).to_be_focused()
        page.keyboard.press("Tab")
        expect(page.locator("#settings-lang-ru")).to_be_focused()
        expect(page.locator("#settings-lang-ru")).to_have_attribute("aria-pressed", "true")
        expect(page.locator("#settings-lang-ru")).to_have_attribute("aria-label", "Русский язык")
        page.keyboard.press("Tab")
        expect(page.locator("#settings-lang-en")).to_be_focused()
        page.keyboard.press("Enter")
        expect(page.locator("html")).to_have_attribute("lang", "en")
        expect(page.locator("#settings-lang-en")).to_be_focused()
        expect(page.locator("#settings-lang-en")).to_have_attribute("aria-pressed", "true")
        expect(page.locator("#settings-lang-ru")).to_have_attribute("aria-pressed", "false")
        # The group and the buttons are named in the language now in use.
        expect(page.locator("#settings-language-label")).to_have_text("Language")
        expect(page.locator("#settings-lang-en")).to_have_attribute("aria-label", "English language")
        expect(page.locator("#settings-lang-ru")).to_have_attribute("aria-label", "Russian language")
        for selector in ("#settings-lang-ru", "#settings-lang-en"):
            box = page.locator(selector).bounding_box()
            assert box and min(box["width"], box["height"]) >= 44, (selector, box)
        # Space works as well and does not need a reload: go back to Russian with the keyboard.
        page.keyboard.press("Shift+Tab")
        expect(page.locator("#settings-lang-ru")).to_be_focused()
        page.keyboard.press("Space")
        expect(page.locator("html")).to_have_attribute("lang", "ru")
        expect(page.locator("#settings-lang-ru")).to_have_attribute("aria-pressed", "true")
        page.keyboard.press("Escape")
        expect(page.locator("#settings-dialog")).to_be_hidden()
        expect(page.locator("#settings-open")).to_be_focused()
        print("PASS keyboard: Tab reaches the switch, Enter/Space toggle it in place, ≥44 px targets", flush=True)


def narrow_both(browser, url):
    """320×740 with ×1.5 text in both languages: inside the viewport, nothing clipped."""
    with game(browser, 320, 740, True) as page:
        page.goto(url)
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        page.evaluate(
            """() => {
                const nodes = [...document.querySelectorAll('body, body *')];
                const sizes = nodes.map(node => parseFloat(getComputedStyle(node).fontSize));
                nodes.forEach((node, i) => { if (sizes[i]) node.style.fontSize = (sizes[i] * 1.5) + 'px'; });
            }"""
        )
        page.wait_for_timeout(150)
        for language, word in (("ru", "Настройки"), ("en", "Settings")):
            write_store(page, PREFS_DB, "settings", {"schema": 1, "sound": True, "volume": 70, "motion": "system", "language": language})
            page.reload()
            expect(page.locator("#app")).not_to_have_attribute("inert", "")
            expect(page.locator("html")).to_have_attribute("lang", language)
            page.evaluate(
                """() => {
                    const nodes = [...document.querySelectorAll('body, body *')];
                    const sizes = nodes.map(node => parseFloat(getComputedStyle(node).fontSize));
                    nodes.forEach((node, i) => { if (sizes[i]) node.style.fontSize = (sizes[i] * 1.5) + 'px'; });
                }"""
            )
            page.wait_for_timeout(150)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (
                language, page.evaluate("document.documentElement.scrollWidth"), 320)
            clipped = page.evaluate(
                """() => [...document.querySelectorAll('button, span, h1, h2, p, b, small, label, output')]
                    .filter(el => {
                        const box = el.getBoundingClientRect();
                        const style = getComputedStyle(el);
                        if (box.width <= 0 || box.height <= 0 || style.visibility === 'hidden') return false;
                        return el.scrollWidth > el.clientWidth + 1 && !el.querySelector('*');
                    })
                    .map(el => (el.id || el.textContent).trim().slice(0, 40))"""
            )
            assert clipped == [], (language, clipped)
            for selector in ("#tab-board", "#tab-room", "#generate", "#order", "#level"):
                text = page.locator(selector).inner_text().strip()
                assert text, (language, selector)
            open_panel(page)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            panel_fit = page.evaluate(
                """() => {
                    const dialog = document.getElementById('settings-dialog');
                    const box = dialog.getBoundingClientRect();
                    return { left: box.left, right: box.right, width: innerWidth,
                             clipped: [...dialog.querySelectorAll('button, label, output, p, h2, span')]
                                .filter(el => el.scrollWidth > el.clientWidth + 1)
                                .map(el => el.id || el.textContent.slice(0, 24)) };
                }"""
            )
            assert panel_fit["left"] >= 0 and panel_fit["right"] <= panel_fit["width"] + 0.5, panel_fit
            assert panel_fit["clipped"] == [], panel_fit
            expect(page.locator("#settings-title")).to_have_text(word)
            # At ×1.5 the sheet is taller than the screen; it must scroll to its own end so no
            # control or note is unreachable. Verify the last node can be brought into view.
            page.locator("#settings-message").scroll_into_view_if_needed()
            reachable = page.evaluate(
                """() => {
                    const dialog = document.getElementById('settings-dialog');
                    const last = document.getElementById('settings-message');
                    const box = last.getBoundingClientRect();
                    const view = dialog.getBoundingClientRect();
                    return { top: box.top, bottom: box.bottom, viewTop: view.top, viewBottom: view.bottom };
                }"""
            )
            assert reachable["bottom"] <= reachable["viewBottom"] + 1, reachable
            page.screenshot(path=str(OUT / f"localization-320x740-text150-{language}.png"), full_page=True)
            page.locator("#settings-close").click()
        # The bottom bar no longer fits on one row at this size; it wraps instead of
        # widening the document (the pre-FR-31 page was 365 px wide here).
        page.screenshot(path=str(OUT / "localization-320x740-text150-en-board.png"), full_page=True)
        print("PASS 320 px and ×1.5 text in RU and EN: no overflow, no clipped labels, panel inside", flush=True)


def video_flow(browser, url):
    """One continuous recording of the switch: RU → EN, whole UI retranslated, order served, reload kept."""
    video_dir = OUT / "localization-video"
    video_dir.mkdir(parents=True, exist_ok=True)
    before = set(video_dir.iterdir())
    context = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1,
                                  has_touch=True, is_mobile=True, reduced_motion="reduce",
                                  record_video_dir=str(video_dir),
                                  record_video_size={"width": 390, "height": 844})
    page = context.new_page()
    try:
        page.goto(url)
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        page.wait_for_timeout(700)
        open_panel(page)
        page.wait_for_timeout(700)
        page.locator("#settings-lang-en").click()
        expect(page.locator("html")).to_have_attribute("lang", "en")
        page.wait_for_timeout(900)
        page.locator("#settings-close").click()
        page.wait_for_timeout(500)
        # A real order in English, including the guest reply.
        page.locator('[data-cell="0"]').press("Enter")
        page.locator('[data-cell="1"]').press("Enter")
        expect(page.locator("#order")).to_have_text("Serve · +12")
        page.locator("#order").click()
        expect(page.locator("#reaction-text")).to_have_text("That is the very taste. Now I am home.")
        page.wait_for_timeout(900)
        page.locator("#tab-room").click()
        page.wait_for_timeout(700)
        page.locator("#tab-board").click()
        page.wait_for_timeout(500)
        open_panel(page)
        expect(page.locator("#settings-lang-en")).to_have_attribute("aria-pressed", "true")
        page.wait_for_timeout(900)
        page.locator("#settings-close").click()
        page.wait_for_timeout(500)
        print("PASS continuous recording: RU→EN applied live, an order served in English, the switch kept", flush=True)
    finally:
        context.close()
        fresh = [p for p in video_dir.iterdir() if p not in before]
        assert len(fresh) == 1, fresh
        shutil.copy2(fresh[0], OUT / "localization-switch.webm")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with serve() as url, sync_playwright() as playwright:
        executable = os.getenv("CHROMIUM_PATH")
        launch = {"executable_path": executable} if executable else {}
        browser = playwright.chromium.launch(**launch)
        try:
            switch_and_reload(browser, url)
            catalog_integrity(browser, url)
            cyrillic_free_in_english(browser, url)
            keyboard_switch(browser, url)
            narrow_both(browser, url)
            video_flow(browser, url)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
