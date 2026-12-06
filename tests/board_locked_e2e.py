"""FR-03: the board the player actually sees must show its locked cells as locked.

Four existing e2e tests assert `.cell.locked` has count 0 - and all four do it *after* the cells
are unlocked. A board with no blocked cells at all passes them. Nothing checked that the three
content-blocked corners exist, are named as unavailable, and are actually unusable, so a renderer
that dropped the `locked` class and the `disabled` flag would stay green.

See docs/workstreams/FR-03-04-05-board-and-merge.md (F2).
"""
from playwright.sync_api import expect

from e2e import serve, game, energy, cell, drag

# garden-5 blocks 29, 34 and 35 (src/content/campaign.ts). Keep this list in sync with the content.
BLOCKED = (29, 34, 35)
LOCKED_LABEL = "Закрыто"


def labels(page):
    return page.locator("[data-cell]").evaluate_all(
        "cells => cells.map(c => c.getAttribute('aria-label'))"
    )


def marked(page):
    return page.locator(".cell.locked").evaluate_all(
        "cells => cells.map(c => Number(c.dataset.cell)).sort((a, b) => a - b)"
    )


def locked_cells_are_walls(browser, url):
    with game(browser) as page:
        page.goto(url)
        energy(page, 60)

        # Exactly the content-blocked cells are marked - not one more, not one less.
        assert marked(page) == list(BLOCKED), f"locked cells are {marked(page)}, expected {list(BLOCKED)}"
        board_size = page.locator("[data-cell]").count()
        assert board_size == 36, f"the shipped board is 36 cells, rendered {board_size}"

        for i in BLOCKED:
            wall = cell(page, i)
            expect(wall).to_be_disabled()
            expect(wall).to_have_attribute("aria-label", f"{i + 1}: {LOCKED_LABEL}")
            # A locked cell is empty and shows the lock mark, not an item.
            expect(wall).not_to_have_attribute("data-kind", "")

        # An ordinary cell must not be dragged into that state by accident.
        expect(cell(page, 0)).not_to_have_class("cell locked")
        expect(cell(page, 0)).to_be_enabled()

        # Being disabled must also mean unusable: dragging onto it must change nothing and must say
        # why. A native `disabled` button swallows clicks, so the gesture is the honest probe.
        before = labels(page)
        drag(page, 0, 29)
        expect(page.locator("#message")).to_contain_text("клетка недоступна")
        assert labels(page) == before, "dragging onto a locked cell changed the board"

        print("PASS FR-03 the three blocked corners are shown, named and unusable", flush=True)


def runs(browser, url):
    locked_cells_are_walls(browser, url)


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
