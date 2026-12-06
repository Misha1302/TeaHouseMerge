"""FR-12 presentation: the player must learn WHY the bag is unavailable and WHEN it refills.

Written before the fix. On the pre-fix revision every assertion here except E5/E7 is
expected to fail; that failure is the negative control (docs/workstreams/FR-12-energy-recovery-visibility.md).
The core already credits energy on the deadline (tests/e2e.py:energy_deadline), so nothing
here touches src/core: this is about what the player can read on screen.
"""
import re

from playwright.sync_api import expect

from e2e import serve, game, energy, stored_progress

GAME_DB = "teahouse-garden"


def set_energy(page, energy_value, deadline_offset=30_000):
    """Rewrite the real record in place: same schema, only the two economy fields change."""
    record = stored_progress(page, database=GAME_DB)
    assert record, "no saved record to edit"
    replacement = dict(record)
    replacement["energy"] = energy_value
    replacement["deadline"] = record["clock"] + deadline_offset if energy_value < 60 else None
    stored_progress(page, replacement, database=GAME_DB)
    page.reload()
    expect(page.locator("#app")).not_to_have_attribute("inert", "")


def snapshot(page):
    return page.evaluate(
        """() => ({
            energy: document.querySelector('#energy').textContent.trim(),
            disabled: document.querySelector('#generate').disabled,
            ariaDisabled: document.querySelector('#generate').getAttribute('aria-disabled'),
            describedBy: document.querySelector('#generate').getAttribute('aria-describedby'),
            hint: document.querySelector('#hint').textContent.trim(),
            message: document.querySelector('#message').textContent.trim(),
            refill: (document.querySelector('#energy-refill') || {}).textContent?.trim() ?? null,
            refillHidden: (document.querySelector('#energy-refill') || {}).hidden ?? null,
        })"""
    )


def no_energy_first_click(browser, url):
    """E1 + E3: a zero-energy player learns the reason, and the hint stops lying."""
    with game(browser, 390, 844, True, virtual_timers=True) as page:
        page.goto(url)
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        set_energy(page, 0)
        s = snapshot(page)
        assert s["energy"] == "0", s
        # E3: the old hint told the player to press a button that cannot be pressed.
        assert "Нажмите на генератор" not in s["hint"], f"E3 hint still misdirects: {s['hint']!r}"
        assert "Press the generator" not in s["hint"], f"E3 hint still misdirects: {s['hint']!r}"
        # E4: a disabled control states that it is disabled for assistive technology.
        assert s["ariaDisabled"] == "true" or s["describedBy"], f"E4 no aria state: {s}"
        # E1: pressing it explains why, instead of doing nothing in silence.
        page.locator("#generate").click(force=True)
        page.wait_for_timeout(300)
        s = snapshot(page)
        assert s["message"].strip(), "E1 pressing an unaffordable button said nothing"
        assert re.search(r"[Ээ]нерг|[Ee]nergy", s["message"]), f"E1 reason not named: {s['message']!r}"
        print("PASS FR-12 zero energy: reason shown, hint stopped misdirecting, aria state set", flush=True)


def refill_is_visible_and_ticks(browser, url):
    """E2: a countdown to the next unit exists and actually decreases."""
    with game(browser, 390, 844, True, virtual_timers=True) as page:
        page.goto(url)
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        set_energy(page, 0)
        first = snapshot(page)
        assert first["refill"] and not first["refillHidden"], f"E2 no refill notice: {first}"
        number = re.search(r"\d+", first["refill"])
        assert number, f"E2 refill notice has no number: {first['refill']!r}"
        start_value = int(number.group())
        assert 1 <= start_value <= 30, f"E2 countdown out of the 30 s interval: {start_value}"
        page.clock.fast_forward(1_000)
        page.wait_for_timeout(150)
        second = snapshot(page)
        number2 = re.search(r"\d+", second["refill"] or "")
        assert number2, f"E2 refill notice vanished while energy < cap: {second['refill']!r}"
        assert int(number2.group()) == start_value - 1, (
            f"E2 countdown did not tick: {start_value} -> {number2.group()}"
        )
        print(f"PASS FR-12 refill notice is shown and ticks down ({start_value} s -> {int(number2.group())} s)", flush=True)


def recovery_returns_control(browser, url):
    """E5: crossing the deadline re-enables the action without any player action.

    The unusable state is expressed as aria-disabled, not the native attribute: a natively
    disabled button swallows the click, and FR-12 needs that click to carry the reason (E1).
    The criterion is unchanged (the action becomes usable again); only the mechanism moved.
    """
    with game(browser, 390, 844, True, virtual_timers=True) as page:
        page.goto(url)
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        set_energy(page, 0)
        before = snapshot(page)
        assert before["ariaDisabled"] == "true", f"E5 action was not marked unusable: {before}"
        page.locator("#generate").click(force=True)
        page.wait_for_timeout(300)
        assert snapshot(page)["energy"] == "0", "E5 a refused click spent energy"
        page.clock.fast_forward(30_001)
        page.wait_for_timeout(300)
        s = snapshot(page)
        assert s["energy"] == "1", f"E5 energy did not come back: {s}"
        assert s["ariaDisabled"] == "false", f"E5 action stayed unusable after the deadline: {s}"
        page.locator("#generate").click()
        page.wait_for_timeout(300)
        assert snapshot(page)["energy"] == "0", "E5 the enabled action did not work after the refill"
        print("PASS FR-12 crossing the deadline re-enables the action on its own", flush=True)


def no_countdown_at_cap(browser, url):
    """E6: at full energy there is nothing to refill, so no countdown is shown."""
    with game(browser, 390, 844, True, virtual_timers=True) as page:
        page.goto(url)
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        set_energy(page, 60)
        s = snapshot(page)
        assert s["energy"] == "60", s
        assert s["refill"] in (None, "") or s["refillHidden"] is True, (
            f"E6 countdown shown at full energy: {s['refill']!r}"
        )
        print("PASS FR-12 no refill countdown at full energy", flush=True)


def english_side(browser, url):
    """E1–E2 in English: the reason and the countdown are translated, not only the chrome."""
    with game(browser, 390, 844, True, virtual_timers=True) as page:
        page.goto(url)
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        page.locator("#settings-open").click()
        page.locator("#settings-lang-en").click()
        page.locator("#settings-close").click()
        page.wait_for_timeout(200)
        set_energy(page, 0)
        s = snapshot(page)
        assert "Press the generator" not in s["hint"], f"E3 EN hint still misdirects: {s['hint']!r}"
        assert s["refill"] and re.search(r"\d+", s["refill"]), f"E2 EN no countdown: {s['refill']!r}"
        page.locator("#generate").click(force=True)
        page.wait_for_timeout(300)
        s = snapshot(page)
        assert re.search(r"[Ee]nergy", s["message"]), f"E1 EN reason not named: {s['message']!r}"
        print("PASS FR-12 English: reason and countdown translated, hint corrected", flush=True)


def both_makers_explain(browser, url):
    """E1 for the second maker too: setAffordable is applied to both, so both must explain.

    One button proving the rule does not prove the other: they are separate elements with
    separate costs, and a future edit could easily patch one and miss the other.
    """
    with game(browser, 390, 844, True, virtual_timers=True) as page:
        page.goto(url)
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        set_energy(page, 0)
        for selector in ("#generate", "#generate-secondary"):
            state = page.locator(selector).evaluate(
                "b => ({aria: b.getAttribute('aria-disabled'), native: b.disabled})"
            )
            assert state["aria"] == "true", f"E1 {selector} not marked unusable: {state}"
            assert state["native"] is False, (
                f"E1 {selector} is natively disabled, so a click cannot carry the reason: {state}"
            )
            page.locator(selector).click(force=True)
            page.wait_for_timeout(350)
            message = page.locator("#message").inner_text()
            assert re.search(r"[Ээ]нерг|[Ee]nergy", message), f"E1 {selector} refusal unnamed: {message!r}"
            assert page.locator("#energy").inner_text() == "0", f"E1 {selector} refusal spent energy"
        print("PASS FR-12 both makers name the reason and spend nothing when refused", flush=True)


def runs(browser, url):
    no_energy_first_click(browser, url)
    both_makers_explain(browser, url)
    refill_is_visible_and_ticks(browser, url)
    recovery_returns_control(browser, url)
    no_countdown_at_cap(browser, url)
    english_side(browser, url)


def main():
    from playwright.sync_api import sync_playwright

    with serve() as url, sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            runs(browser, url)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
