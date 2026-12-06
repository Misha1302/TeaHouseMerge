"""FR-02 first cycle: every screen the player is on must carry a hint for THAT screen.

Written before the fix (docs/workstreams/FR-02-first-cycle-tutorial.md). On the pre-fix
revision `ada7978` the room scenario fails, because #hint lives inside #board-view and the
room hides the whole board view. That failure is the negative control N1.

Nothing here touches src/core or the save schema: the defect is that the room has no
visible guidance, while the core already knows which step the player is on.
"""
from playwright.sync_api import expect

from e2e import serve, game

VISIBLE = """() => {
  const shown = e => {
    if (!e) return false;
    if (e.closest('[hidden]')) return false;
    const r = e.getBoundingClientRect(), st = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && st.visibility !== 'hidden' && st.display !== 'none';
  };
  // The criterion is "the player sees guidance on this screen", not which element carries it:
  // the board has #hint, the room may carry its own line. Check what is actually readable.
  const hintEl = ['#hint', '#room-hint'].map(s => document.querySelector(s)).find(shown);
  return {
    board: shown(document.querySelector('#board-view')),
    room: shown(document.querySelector('#room-view')),
    hint: Boolean(hintEl),
    hintText: hintEl ? hintEl.textContent.trim() : null,
    order: shown(document.querySelector('#order')),
    repair: shown(document.querySelector('#repair')),
    dialogue: (document.querySelector('#dialogue') || {}).textContent?.trim() ?? null,
    storyVisible: shown(document.querySelector('#story')),
    storyFace: shown(document.querySelector('.story-face')),
  };
}"""


def open_tab(page, tab):
    page.locator(f"#tab-{tab}").click()
    page.wait_for_timeout(300)


def first_order_ready(page):
    page.locator("#generate").click()
    page.wait_for_timeout(250)
    page.locator('[data-cell="0"]').press("Enter")
    page.locator('[data-cell="1"]').press("Enter")
    page.wait_for_timeout(350)
    expect(page.locator("#order")).to_be_enabled()


def hint_visible_on_both_screens(browser, url):
    """F1: the hint must be readable wherever the player stands."""
    with game(browser, 390, 844, True) as page:
        page.goto(url)
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        board = page.evaluate(VISIBLE)
        assert board["board"] and not board["room"], f"F1 expected the board first: {board}"
        assert board["hint"], f"F1 no hint on the board: {board}"

        open_tab(page, "room")
        room = page.evaluate(VISIBLE)
        assert room["room"] and not room["board"], f"F1 room did not open: {room}"
        assert room["hint"], (
            "F1 the room shows no hint at all: #hint is inside #board-view, which the room hides"
        )
        assert room["hintText"], f"F1 the room hint is empty: {room}"
        print(f"PASS FR-02 the room carries its own hint: {room['hintText']!r}", flush=True)


def room_hint_matches_the_screen(browser, url):
    """F2: a hint on the room screen must not send the player to the room.

    The criterion is directional: a room hint may only name work that happens HERE. Saying
    "the tea house can be refreshed" is correct on this screen; telling the player to go and
    visit the tea house is not. So check the verb of travel, not the noun.
    """
    def sends_away(text):
        """True when the line tells the player to go somewhere, rather than to act here."""
        low = text.lower()
        travel = ("заглян", "перейд", "отправляйтесь", "visit the tea house",
                  "go to the tea house", "head to the tea house")
        return any(word in low for word in travel)

    with game(browser, 390, 844, True) as page:
        page.goto(url)
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        open_tab(page, "room")
        fresh = page.evaluate(VISIBLE)["hintText"]
        assert not sends_away(fresh), (
            f"F2 the room tells the player to go and visit the room: {fresh!r}"
        )
        # The room hint must say what this screen has (or has not) to offer, in any wording.
        low = fresh.lower()
        assert any(word in low for word in ("чайн", "стол", "разговор", "tea", "table", "conversation")), (
            f"F2 the room hint names nothing of this screen: {fresh!r}"
        )

        open_tab(page, "board")
        first_order_ready(page)
        page.locator("#order").click()
        page.wait_for_timeout(600)
        open_tab(page, "room")
        repairable = page.evaluate(VISIBLE)["hintText"]
        assert not sends_away(repairable), (
            f"F2 the room still points away from itself when repair is available: {repairable!r}"
        )
        assert "обнов" in repairable.lower() or "refresh" in repairable.lower(), (
            f"F2 when repair is available the room hint must name the repair: {repairable!r}"
        )
        print(f"PASS FR-02 the room hint names room work: {repairable!r}", flush=True)


def blocked_repair_is_a_state_line(browser, url):
    """F3: a blocked repair is explained by a state line, not by a talking portrait."""
    with game(browser, 390, 844, True) as page:
        page.goto(url)
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        open_tab(page, "room")
        state = page.evaluate(VISIBLE)
        assert not state["repair"] or page.locator("#repair").is_enabled() is False, (
            f"F3 the repair should be blocked on a fresh profile: {state}"
        )
        # The reason must live in a dedicated state element, not in the story paragraph.
        reason = page.evaluate(
            """() => {
              const el = document.querySelector('#repair-state');
              if (!el || el.closest('[hidden]')) return null;
              return el.textContent.trim();
            }"""
        )
        assert reason, "F3 blocked repair has no state line (#repair-state missing or empty)"
        assert "заказ" in reason.lower() or "order" in reason.lower(), (
            f"F3 the state line must name the condition: {reason!r}"
        )
        # The story paragraph must not be the carrier of that condition.
        story = state["dialogue"] or ""
        assert story != reason, f"F3 the condition is still carried by the story paragraph: {story!r}"
        print(f"PASS FR-02 blocked repair explained by a state line: {reason!r}", flush=True)

        # The portrait stays with the story: with no dialogue there is nothing to illustrate.
        assert not state["storyFace"], (
            f"F3 a portrait is drawn for a non-story state: {state}"
        )


def dialogue_keeps_its_portrait(browser, url):
    """F4 (regression): splitting the state line must not strip the story of its portrait."""
    with game(browser, 390, 844, True) as page:
        page.goto(url)
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        first_order_ready(page)
        page.locator("#order").click()
        page.wait_for_timeout(600)
        open_tab(page, "room")
        page.locator("#repair").click()
        page.wait_for_timeout(600)
        state = page.evaluate(VISIBLE)
        assert state["storyFace"], f"F4 the dialogue lost its portrait: {state}"
        assert "Мэй" in (state["dialogue"] or ""), f"F4 the dialogue line changed: {state}"
        page.locator("#next-dialogue").click()
        page.wait_for_timeout(300)
        assert state["hintText"], f"F4 no room hint during the dialogue: {state}"
        print("PASS FR-02 the story keeps its portrait while a room hint is present", flush=True)


def runs(browser, url):
    hint_visible_on_both_screens(browser, url)
    room_hint_matches_the_screen(browser, url)
    blocked_repair_is_a_state_line(browser, url)
    dialogue_keeps_its_portrait(browser, url)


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
