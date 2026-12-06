"""FR-01: opening the game restores the last confirmed state, and never trades a record for a new one.

The behaviour these checks pin down already existed before the test (see
docs/workstreams/FR-01-launch-resume.md). They exist so a future change cannot quietly start
creating a profile on top of a record the build merely does not understand.
"""

import json
import sys

from playwright.sync_api import sync_playwright

from e2e import CLOCK, game, serve, stored_progress

GAME_DB = "teahouse-garden"
READY = "() => { const a = document.querySelector('#app'); return a && !a.hasAttribute('inert'); }"


def booted(page, timeout=15000):
    try:
        page.wait_for_function(READY, timeout=timeout)
    except Exception:
        why = page.evaluate(
            """() => ({
                message: document.querySelector('#message')?.textContent.trim() ?? '',
                recoveryVisible: (() => { const n = document.querySelector('#save-recovery'); return n ? !n.hidden : false; })(),
                body: document.body.innerHTML.length,
            })"""
        )
        raise AssertionError(f"boot did not finish: {why!r}")


def screen(page):
    return page.evaluate(
        """() => ({
            energy: document.querySelector('#energy').textContent.trim(),
            coins: document.querySelector('#coins').textContent.trim(),
            orderName: document.querySelector('#order-name').textContent.trim(),
            board: [...document.querySelectorAll('[data-cell]')].map(c => c.getAttribute('aria-label')),
        })"""
    )


def delete_database(page, name):
    page.evaluate(
        """(db) => new Promise(r => {
            const q = indexedDB.deleteDatabase(db);
            q.onsuccess = () => r('success');
            q.onerror = () => r('error');
            q.onblocked = () => r('blocked');
        })""",
        name,
    )


def reload_resumes_the_same_game(browser, url):
    """S1: a plain reload resumes exactly what the player left."""
    with game(browser, 390, 844, True) as page:
        page.goto(url)
        booted(page)
        page.locator('[data-cell="0"]').press("Enter")
        page.locator('[data-cell="1"]').press("Enter")
        page.wait_for_timeout(200)
        page.locator("#order").click()
        page.wait_for_timeout(700)
        before = screen(page)
        page.reload()
        booted(page)
        page.wait_for_timeout(400)
        assert screen(page) == before, "S1 a reload changed what the player was looking at"
        print("PASS FR-01 a reload resumes the same board, order and balance", flush=True)


def a_profile_is_created_only_when_none_exists(browser, url):
    """S2: no record means a fresh profile; an existing record means no fresh profile."""
    with game(browser, 390, 844, True) as page:
        page.goto(url)
        booted(page)
        existing = stored_progress(page, database=GAME_DB)
        assert existing, "S2 nothing was stored on a first load"

        # The other half of the rule: an existing record must not be replaced by a profile.
        page.locator('[data-cell="0"]').press("Enter")
        page.locator('[data-cell="1"]').press("Enter")
        page.wait_for_timeout(200)
        page.locator("#order").click()
        page.wait_for_timeout(700)
        earned = stored_progress(page, database=GAME_DB)
        assert earned["revision"] > existing["revision"] and earned["coins"] > 0, (
            f"S2 the setup did not produce progress: {earned!r}"
        )
        page.reload()
        booted(page)
        page.wait_for_timeout(400)
        kept = stored_progress(page, database=GAME_DB)
        assert kept == earned, (
            "S2 an existing record was replaced by a fresh profile on load: "
            f"revision {earned.get('revision')!r} -> {kept.get('revision')!r}, "
            f"coins {earned.get('coins')!r} -> {kept.get('coins')!r}"
        )

        delete_database(page, GAME_DB)
        page.reload()
        booted(page)
        page.wait_for_timeout(500)
        created = stored_progress(page, database=GAME_DB)
        assert created, "S2 a missing record was not replaced by a profile"
        assert created["revision"] == 0 and created["coins"] == 0, (
            f"S2 the created record is not a fresh profile: {created!r}"
        )
        print("PASS FR-01 a profile is created only when the record is really gone", flush=True)


def an_unknown_schema_is_never_traded_for_a_new_profile(browser, url):
    """S3: a record this build does not understand survives, untouched, and no profile replaces it."""
    with game(browser, 390, 844, True) as page:
        page.goto(url)
        booted(page)
        record = stored_progress(page, database=GAME_DB)
        future = {**record, "schema": 999, "coins": 4242}
        stored_progress(page, future, database=GAME_DB)

        page.reload()
        page.wait_for_timeout(1200)
        assert page.evaluate("() => document.querySelector('#app').hasAttribute('inert')"), (
            "S3 the unreadable record did not put the game into its recovery state"
        )
        kept = stored_progress(page, database=GAME_DB)
        assert kept == future, (
            "S3 an unknown schema was overwritten instead of being left alone: "
            f"{kept.get('schema')!r} / coins {kept.get('coins')!r}"
        )
        print("PASS FR-01 an unknown save schema is left untouched", flush=True)


SCENARIOS = (
    reload_resumes_the_same_game,
    a_profile_is_created_only_when_none_exists,
    an_unknown_schema_is_never_traded_for_a_new_profile,
)


def main():
    with serve() as url, sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            for scenario in SCENARIOS:
                scenario(browser, url)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
