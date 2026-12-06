"""FR-24: a corrupted save must not be a dead end.

Expectations R1-R6 are written in docs/workstreams/FR-24-explicit-recovery.md BEFORE this file.
On the pre-fix revision (`5af5788`) R1, R2, R3 and R5 fail: the player gets one generic message,
no copy, no reset, and zero usable controls. R4 and R6 are the "do not break" side.

Two different causes must not share one message:
  - storage itself is unavailable (access) -> retry after access returns;
  - the record is unreadable (content)    -> the record is intact, here is a copy, here is a reset.
"""
import json

from playwright.sync_api import expect

from e2e import serve, game, stored_progress

GAME_DB = "teahouse-garden"

# The generic text that existed before. It must still exist for an unclassified cause,
# but it must stop being the only answer to both known causes.
GENERIC = "Сохранение недоступно или повреждено"

USABLE = """() => {
    const visible = e => {
        if (e.disabled) return false;
        const r = e.getBoundingClientRect();
        if (r.width === 0 || r.height === 0) return false;
        if (e.closest('[hidden]')) return false;
        if (e.closest('dialog:not([open])')) return false;
        for (let n = e; n; n = n.parentElement)
            if (n.hasAttribute && n.hasAttribute('inert')) return false;
        return true;
    };
    return [...document.querySelectorAll('button,a[href],input')]
        .filter(visible).map(e => e.id || e.textContent.trim().slice(0, 24));
}"""


def corrupt(page):
    """Replace the real record with one that cannot pass validateState, then reload."""
    record = stored_progress(page, database=GAME_DB)
    assert record, "no saved record to corrupt"
    damaged = {**record, "energy": -1}
    stored_progress(page, damaged, database=GAME_DB)
    page.reload()
    expect(page.locator("#app")).to_have_attribute("inert", "")
    return damaged


def message(page):
    return page.locator("#message").text_content().strip()


def booted(page, timeout=15000):
    """Wait for boot and, if it failed, say WHY instead of a bare timeout.

    The pre-fix build removed `inert` on every successful load; an `inert` that stays means
    boot threw. The message tells which failure it was, so a red run is diagnosable without
    re-running it.
    """
    try:
        page.wait_for_function(
            "() => !document.querySelector('#app').hasAttribute('inert')", timeout=timeout
        )
    except Exception:
        why = page.evaluate(
            """() => ({
                message: document.querySelector('#message')?.textContent.trim() ?? '',
                recoveryVisible: !document.querySelector('#save-recovery')?.hidden,
                body: document.body.innerHTML.length,
            })"""
        )
        raise AssertionError(f"boot did not finish: {why!r}")


def corrupt_record_is_explained(browser, url):
    """R1 + R5: the content cause is named, and the player is not locked out."""
    with game(browser, 390, 844, True) as page:
        page.goto(url)
        booted(page)
        corrupt(page)

        text = message(page)
        # R1: this is a content problem, not an access problem. The pre-fix text only
        # spoke about access ("reload after access is restored"), which never helps here.
        assert GENERIC in text or "не читается" in text, text
        # Naming the damage is legitimate for a record that is actually damaged; blaming
        # access is not, because access is fine in this scenario.
        assert "восстановления доступа" not in text, (
            f"R1 the unreadable record is blamed on access: {text!r}"
        )
        assert "не читается" in text, (
            f"R1 the unreadable record is not named as unreadable: {text!r}"
        )

        # R5: there is at least one thing the player can actually do, outside #app.
        usable = page.evaluate(USABLE)
        outside = page.evaluate(
            """() => [...document.querySelectorAll('button,a[href]')].filter(e => {
                if (e.disabled) return false;
                const r = e.getBoundingClientRect();
                if (r.width === 0 || r.height === 0) return false;
                for (let n = e; n; n = n.parentElement)
                    if (n.hasAttribute && n.hasAttribute('inert')) return false;
                return !e.closest('#app');
            }).map(e => e.id || e.textContent.trim().slice(0, 24))"""
        )
        assert outside, f"R5 a corrupted save is still a dead end: usable={usable!r}"
        print(f"PASS FR-24 an unreadable record is named and the player is not locked out: {usable}", flush=True)


def copy_matches_the_record(browser, url):
    """R2: the copy the player downloads is the record that is actually stored."""
    with game(browser, 390, 844, True) as page:
        page.goto(url)
        booted(page)
        damaged = corrupt(page)

        download_button = page.locator("#save-copy")
        expect(download_button).to_be_visible()
        with page.expect_download() as caught:
            download_button.click()
        payload = json.loads(open(caught.value.path(), encoding="utf-8").read())

        # The oracle is the object this test wrote, never the button's own readRaw().
        assert payload == damaged, (
            "R2 the copy is not the stored record: "
            f"keys {sorted(payload)!r} vs {sorted(damaged)!r}"
        )
        # The original is still untouched after taking the copy.
        assert stored_progress(page, database=GAME_DB) == damaged, "R2 the copy changed the record"
        print(f"PASS FR-24 the copy is the stored record, {len(payload)} fields", flush=True)


def reset_needs_confirmation(browser, url):
    """R3: one click never deletes progress; the second, confirmed one does."""
    with game(browser, 390, 844, True) as page:
        page.goto(url)
        booted(page)
        damaged = corrupt(page)

        first = page.locator("#save-reset")
        expect(first).to_be_visible()
        first.click()
        page.wait_for_timeout(200)
        # After the first click the record is still there — that is the whole point.
        assert stored_progress(page, database=GAME_DB) == damaged, (
            "R3 a single click already destroyed the record"
        )
        confirm = page.locator("#save-reset-confirm")
        expect(confirm).to_be_visible()
        print("PASS FR-24 the first click arms the reset and keeps the record", flush=True)


def reset_starts_a_new_profile(browser, url):
    """R4: after the explicit confirmation the game really starts over."""
    with game(browser, 390, 844, True) as page:
        page.goto(url)
        booted(page)
        corrupt(page)
        page.locator("#save-reset").click()
        page.wait_for_timeout(200)
        page.locator("#save-reset-confirm").click()
        page.wait_for_timeout(400)
        # R4: the app deletes the record but does not reload by itself; entering the new
        # profile is a separate, explicit step.
        page.reload()
        booted(page)

        fresh = page.evaluate(
            """() => ({
                energy: document.querySelector('#energy').textContent.trim(),
                coins: document.querySelector('#coins').textContent.trim(),
                message: document.querySelector('#message').textContent.trim(),
            })"""
        )
        assert fresh["message"] == "", f"R4 a new profile still shows an error: {fresh!r}"
        assert fresh["energy"] == "60", f"R4 the new profile is not at the cap: {fresh!r}"
        assert fresh["coins"] == "0", f"R4 the new profile did not start from zero: {fresh!r}"
        stored = stored_progress(page, database=GAME_DB)
        assert stored["revision"] == 0, f"R4 the new record is not a fresh one: {stored['revision']}"
        assert stored["progress"]["orders"] == 0, stored["progress"]
        print("PASS FR-24 an explicit reset starts a clean profile", flush=True)


def the_record_is_never_overwritten(browser, url):
    """R6: loading a record we cannot read must not replace it.

    Deliberately does not go through `corrupt()`: this check is about the stored bytes,
    so it must not depend on the error being shown. A build that silently replaces the
    record and a build that shows the error but replaces it anyway are both caught here.
    """
    with game(browser, 390, 844, True) as page:
        page.goto(url)
        booted(page)
        record = stored_progress(page, database=GAME_DB)
        damaged = {**record, "energy": -1}
        stored_progress(page, damaged, database=GAME_DB)

        page.reload()
        page.wait_for_timeout(600)
        assert stored_progress(page, database=GAME_DB) == damaged, (
            "R6 an unreadable record was overwritten while loading"
        )
        page.reload()
        page.wait_for_timeout(600)
        assert stored_progress(page, database=GAME_DB) == damaged, (
            "R6 the second reload overwrote the record"
        )
        print("PASS FR-24 an unreadable record survives reloads untouched", flush=True)


def failure_screen_speaks_the_chosen_language(browser, url):
    """R8: a player who chose English must not be shown Russian on the failure screen."""
    with game(browser, 390, 844, True) as page:
        page.goto(url)
        booted(page)
        page.locator("#settings-open").click()
        page.locator("#settings-lang-en").click()
        page.locator("#settings-close").click()
        page.wait_for_timeout(200)
        corrupt(page)
        visible_cyrillic = page.evaluate(
            """() => {
                const cyr = /[\u0400-\u04FF]/;
                return [...document.querySelectorAll('body *')].filter(e => {
                    const r = e.getBoundingClientRect();
                    if (r.width === 0 || r.height === 0) return false;
                    if (e.children.length) return false;
                    const text = (e.textContent || '').trim();
                    return text && cyr.test(text);
                }).map(e => [e.id || e.tagName, e.textContent.trim()]);
            }"""
        )
        assert visible_cyrillic == [], (
            f"R8 Russian text is shown to an English player on the failure screen: {visible_cyrillic!r}"
        )
        print("PASS FR-24 the failure screen stays in the chosen language", flush=True)


def inert_app_does_not_look_playable(browser, url):
    """R7: the skeleton under an inert app must not pass for a live game.

    Measured, not judged by eye: the rendered subtree is visibly dimmed/desaturated, and the
    recovery controls keep full opacity so they stay readable.
    """
    with game(browser, 390, 844, True) as page:
        page.goto(url)
        booted(page)
        corrupt(page)
        style = page.evaluate(
            """() => {
                const app = getComputedStyle(document.querySelector('#app'));
                const box = getComputedStyle(document.querySelector('#save-recovery'));
                return {opacity: parseFloat(app.opacity), filter: app.filter, boxOpacity: parseFloat(box.opacity)};
            }"""
        )
        assert style["opacity"] < 0.9, (
            f"R7 the inert game is drawn at full strength: {style!r}"
        )
        assert style["boxOpacity"] == 1, (
            f"R7 the recovery controls are dimmed with the dead game: {style!r}"
        )
        print(f"PASS FR-24 the inert game is visibly not playable (opacity {style['opacity']})", flush=True)


def a_failed_write_mid_game_is_not_a_dead_end(browser, url):
    """R9: a real write failure during play must not strand the player.

    The failure is injected at the storage API, not stubbed in app code, so this exercises the
    real catch path in the game: surfacing, inert #app and whatever recovery is offered.
    """
    with game(browser, 390, 844, True) as page:
        page.goto(url)
        booted(page)
        before = stored_progress(page, database=GAME_DB)
        page.evaluate(
            """() => {
                IDBObjectStore.prototype.put = function () {
                    throw new DOMException('quota exceeded', 'QuotaExceededError');
                };
            }"""
        )
        page.locator('[data-cell="0"]').press("Enter")
        page.locator('[data-cell="1"]').press("Enter")
        page.wait_for_timeout(700)

        text = message(page)
        # The record was never damaged, only the write failed; a destructive control here
        # would invite the player to delete a save that is perfectly fine.
        assert "повреждено" not in text, f"R9 a failed write blames the record: {text!r}"
        usable = page.evaluate(USABLE)
        assert usable == ["save-reload"], (
            f"R9 a failed write leaves the player with no action: {usable!r}"
        )
        assert page.evaluate("() => document.querySelector('#save-reset').hidden"), (
            "R9 a failed write offers to delete a record that is intact"
        )

        # R9a: the failed write left the stored record exactly as it was.
        page.locator("#save-reload").click()
        booted(page)
        page.wait_for_timeout(500)
        after = stored_progress(page, database=GAME_DB)
        assert after == before, "R9a a failed write changed the stored record"
        print("PASS FR-24 a failed write mid-game offers a reload and keeps the record", flush=True)


def storage_outage_is_not_a_broken_record(browser, url):
    """R1, second half: an unavailable store must not claim the record is damaged."""
    context = browser.new_context(
        viewport={"width": 390, "height": 844}, has_touch=True, is_mobile=True,
        reduced_motion="reduce",
    )
    try:
        context.add_init_script("indexedDB.open = function () { throw new Error('blocked by policy'); };")
        page = context.new_page()
        page.goto(url)
        page.wait_for_timeout(800)
        text = page.locator("#message").text_content().strip()
        expect(page.locator("#app")).to_have_attribute("inert", "")
        assert "доступ" in text.lower(), (
            f"R1 an unavailable store does not say it is about access: {text!r}"
        )
        # R9: the two causes were still sharing "недоступно или повреждено". With the cause
        # known to be access, the record must not be called damaged as well.
        assert "повреждено" not in text, (
            f"R1 an access failure still calls the record damaged: {text!r}"
        )
        # And the dead end is gone: the advice can be carried out.
        assert page.evaluate(USABLE) == ["save-reload"], (
            f"R9 an access failure leaves no way to act: {page.evaluate(USABLE)!r}"
        )
        print(f"PASS FR-24 an unavailable store is not reported as a broken record: {text[:60]!r}", flush=True)
    finally:
        context.close()


def main():
    with serve() as url:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            try:
                corrupt_record_is_explained(browser, url)
                copy_matches_the_record(browser, url)
                reset_needs_confirmation(browser, url)
                reset_starts_a_new_profile(browser, url)
                the_record_is_never_overwritten(browser, url)
                inert_app_does_not_look_playable(browser, url)
                failure_screen_speaks_the_chosen_language(browser, url)
                storage_outage_is_not_a_broken_record(browser, url)
                a_failed_write_mid_game_is_not_a_dead_end(browser, url)
            finally:
                browser.close()


if __name__ == "__main__":
    main()
