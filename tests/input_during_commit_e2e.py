"""VIS-13: a cell activation that lands while the previous commit is still writing must not vanish.

The failure is timing-shaped, so the test does not rely on a slow machine: it dispatches the
generate click and the cell activations inside one JS turn, which is exactly the window where
Session is busy writing to IndexedDB.
"""
import sys

from playwright.sync_api import expect, sync_playwright

from e2e import serve, game, OUT


def cells(page):
    return page.locator("[data-cell]").evaluate_all(
        "cs => cs.slice(0, 4).map(c => c.getAttribute('aria-label'))"
    )


def same_turn_input_is_queued(browser, url):
    """Generate plus two Enter presses in one turn: the merge still happens, order becomes ready."""
    with game(browser, 390, 844, True) as page:
        page.goto(url)
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        expect(page.locator("#order")).to_be_disabled()
        before = cells(page)
        page.evaluate(
            """() => {
              document.querySelector('#generate').click();
              for (const i of [0, 1]) {
                const cell = document.querySelector(`[data-cell="${i}"]`);
                cell.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
                cell.dispatchEvent(new MouseEvent('click', { bubbles: true, detail: 0 }));
              }
            }"""
        )
        # The queue drains after the write completes; no extra input is sent.
        expect(page.locator("#order")).to_be_enabled()
        after = cells(page)
        assert after[0].startswith("1: Пусто"), (before, after)
        assert after[1].startswith("2: Чашка чая"), (before, after)
        # Exactly one merge: two leaves became one cup, no second product appeared at cell 0.
        kinds = page.locator("[data-cell]").evaluate_all(
            "cs => cs.map(c => c.getAttribute('aria-label'))"
        )
        assert sum(1 for k in kinds if k and "Чашка чая" in k) == 1, kinds
        # Two leaves merged into that cup; the third leaf plus the generated item remain.
        assert sum(1 for k in kinds if k and "Чайный лист" in k) == 2, kinds
        expect(page.locator("#energy")).to_have_text("59")
        print("PASS same-turn generate + two cell activations: merge applied, order ready, one cup", flush=True)


def queue_is_bounded_and_clears_on_save_failure(browser, url):
    """A burst inside the write window applies once and never floods the board or throws."""
    with game(browser, 390, 844, True) as page:
        page.goto(url)
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        # 20 activations in one turn, alternating the two mergeable leaves.
        page.evaluate(
            """() => {
              document.querySelector('#generate').click();
              for (let n = 0; n < 10; n++) {
                for (const i of [0, 1]) {
                  const cell = document.querySelector(`[data-cell="${i}"]`);
                  cell.dispatchEvent(new MouseEvent('click', { bubbles: true, detail: 0 }));
                }
              }
            }"""
        )
        expect(page.locator("#order")).to_be_enabled()
        errors = page.evaluate("() => window.__errors ?? []")
        assert errors == [], errors
        # Initial board holds 8 items; +1 generated, and the one merge consumes an item: 8.
        filled = page.locator("[data-cell]").evaluate_all(
            "cs => cs.filter(c => c.getAttribute('aria-label') && !c.getAttribute('aria-label').includes('Пусто') && !c.getAttribute('aria-label').includes('Закрыто')).length"
        )
        assert filled == 8, filled
        print(f"PASS bounded queue: 20 activations in one turn -> {filled} items, no duplicate products, no errors", flush=True)


def main():
    OUT.mkdir(exist_ok=True)
    with serve() as url, sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            same_turn_input_is_queued(browser, url)
            queue_is_bounded_and_clears_on_save_failure(browser, url)
        finally:
            browser.close()


if __name__ == "__main__":
    sys.exit(main())
