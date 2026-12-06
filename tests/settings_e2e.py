"""FR-26 through the real UI: separate preferences, working sound, player-chosen motion.

Sound is observed by instrumenting the browser's own AudioContext before any page
script runs: the count of created contexts/oscillators and their frequencies, not a flag.
No audio files are involved: the cues are procedural oscillators.
"""
import os
import shutil

from playwright.sync_api import expect, sync_playwright

from e2e import serve, game, energy, coins, OUT

GAME_DB = "teahouse-garden"
PREFS_DB = "teahouse-preferences"

# Runs before the app module; wraps the real constructors the game would use.
INSTRUMENT = """
(() => {
  const stats = { contexts: 0, oscillators: [], gains: [], starts: 0 };
  window.__audio = stats;
  const Real = window.AudioContext;
  window.AudioContext = class extends Real {
    constructor(...args) { super(...args); stats.contexts++; }
    createOscillator() {
      const oscillator = super.createOscillator();
      const start = oscillator.start.bind(oscillator);
      oscillator.start = (...args) => { stats.starts++; stats.oscillators.push(oscillator.frequency.value); return start(...args); };
      return oscillator;
    }
    createGain() { const gain = super.createGain(); stats.gains.push(gain); return gain; }
  };
})();
"""

# Records every animation the page starts, so a 240 ms effect cannot be missed or faked by
# checking at the wrong moment: the test reads the log, not the transient live state.
ANIMATE_LOG = """
(() => {
  const log = [];
  window.__anims = log;
  const real = Element.prototype.animate;
  Element.prototype.animate = function (frames, options) {
    const animation = real.call(this, frames, options);
    const id = { current: '' };
    // The id is assigned by the caller right after animate() returns.
    queueMicrotask(() => { if (animation.id) log.push(animation.id); });
    return animation;
  };
})();
"""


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


def audio(page):
    return page.evaluate("() => window.__audio")


def panel_open(page):
    """Open the panel the way a player does and assert focus lands inside it."""
    page.locator("#settings-open").click()
    expect(page.locator("#settings-dialog")).to_be_visible()
    assert page.evaluate("document.activeElement?.id") == "settings-close", page.evaluate("document.activeElement?.id")


def sound_off_creates_nothing(browser, url):
    """Muted play builds no audio graph and starts no oscillator, while the game still works."""
    with game(browser, 390, 844, True) as page:
        page.add_init_script(INSTRUMENT)
        page.goto(url)
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        write_store(page, PREFS_DB, "settings", {"schema": 1, "sound": False, "volume": 70, "motion": "system"})
        page.reload()
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        # The panel reflects the muted record.
        panel_open(page)
        expect(page.locator("#settings-sound")).to_have_attribute("aria-pressed", "false")
        expect(page.locator("#settings-sound")).to_have_text("Выключен")
        page.locator("#settings-close").click()
        # Two real gestures and a merge: still no context, no oscillator, no node.
        page.locator("#generate").click()
        page.locator('[data-cell="0"]').press("Enter")
        page.locator('[data-cell="1"]').press("Enter")
        expect(page.locator("#order")).to_be_enabled()
        page.locator("#order").click()
        coins(page, 12)
        stats = audio(page)
        assert stats == {"contexts": 0, "oscillators": [], "gains": [], "starts": 0}, stats
        print(f"PASS muted play: no AudioContext and no oscillator after gestures {stats}", flush=True)


def sound_on_plays(browser, url):
    """Sound on: a real context, one cue per committed event, master gain follows volume."""
    with game(browser, 390, 844, True) as page:
        page.add_init_script(INSTRUMENT)
        page.goto(url)
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        write_store(page, PREFS_DB, "settings", {"schema": 1, "sound": True, "volume": 40, "motion": "system"})
        page.reload()
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        assert audio(page)["contexts"] == 0, "no graph before a gesture"
        # First gesture is a game control, not the panel: the graph unlocks there.
        page.locator("#generate").click()
        assert audio(page)["contexts"] == 1, audio(page)
        master = page.evaluate("() => window.__audio.gains[0].gain.value")
        assert abs(master - 0.4) < 1e-6, master
        # The served order plays the own 'order' cue.
        page.locator('[data-cell="0"]').press("Enter")
        page.locator('[data-cell="1"]').press("Enter")
        expect(page.locator("#order")).to_be_enabled()
        page.locator("#order").click()
        coins(page, 12)
        assert audio(page)["oscillators"] == [660, 880], audio(page)["oscillators"]
        # An invalid merge plays the refusal cue.
        before = len(audio(page)["oscillators"])
        page.locator('[data-cell="2"]').press("Enter")
        page.locator('[data-cell="3"]').press("Enter")
        expect(page.locator("#message")).to_contain_text("одинаковые")
        assert audio(page)["oscillators"][before:] == [220, 175], audio(page)["oscillators"][before:]
        # The first repair raises the level (32 XP) and appends the level cue.
        page.locator("#tab-room").click()
        expect(page.locator("#repair")).to_be_enabled()
        page.locator("#repair").click()
        expect(page.locator("#level")).to_have_text("Уровень 2")
        level_first = audio(page)["oscillators"]
        assert len(level_first) >= 4, level_first
        assert all(abs(a - b) < 0.01 for a, b in zip(level_first[-3:], [523.25, 659.25, 783.99])), level_first[-3:]
        errors = page.evaluate("() => window.__errors ?? []")
        assert errors == [], errors
        print(f"PASS sound on: 1 context, master gain {master}, cues {audio(page)['oscillators']}", flush=True)


def motion_choice(browser, url):
    """System asks for no change; the player forces reduced motion and it really applies."""
    context = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1,
                                  has_touch=True, is_mobile=True, reduced_motion="no-preference")
    errors = []
    context.on("page", lambda p: p.on("pageerror", lambda e: errors.append(str(e))))
    page = context.new_page()
    page.add_init_script(ANIMATE_LOG)
    try:
        page.goto(url)
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        expect(page.locator("html")).to_have_attribute("data-motion", "full")
        # Feed forward: a commit animates while motion is full. The commit is an IndexedDB
        # round trip, so wait for its visible effect before reading the animation log.
        start = page.locator("#energy").inner_text()
        page.locator("#generate").click()
        expect(page.locator("#energy")).not_to_have_text(start)
        page.wait_for_function("() => window.__anims.includes('tea-feedback:spawn')")
        # The player forces reduction from the panel, using a real control.
        panel_open(page)
        expect(page.locator("#settings-motion")).to_have_attribute("aria-pressed", "false")
        page.locator("#settings-motion").click()
        expect(page.locator("#settings-motion")).to_have_attribute("aria-pressed", "true")
        expect(page.locator("#settings-motion")).to_have_text("Включено")
        expect(page.locator("html")).to_have_attribute("data-motion", "reduce")
        page.locator("#settings-close").click()
        # Feed-forward proof: the second commit really happened, and it started no spawn effect.
        before = len(page.evaluate("() => window.__anims"))
        second = page.locator("#energy").inner_text()
        page.locator("#generate").click()
        expect(page.locator("#energy")).not_to_have_text(second)
        page.wait_for_timeout(120)
        after = page.evaluate("() => window.__anims")
        assert 'tea-feedback:spawn' not in after[before:], after[before:]
        transition = page.evaluate("() => getComputedStyle(document.querySelector('.xp-track i')).transitionDuration")
        seconds = float(transition.removesuffix('s').replace('ms', 'e-3')) if transition.endswith('s') else 1
        assert seconds < 0.01, transition
        # The board transition animation is suppressed through the same attribute.
        page.locator("#tab-room").click()
        page.locator("#tab-board").click()
        assert not page.evaluate("() => document.getAnimations().some(a => a.animationName === 'appear')")
        assert not errors, errors
        print(f"PASS forced reduced motion: data-motion=reduce, animations suppressed, transition {transition}", flush=True)
    finally:
        context.close()


def keyboard_and_targets(browser, url):
    """Tab to the panel, Enter opens, Escape closes and returns focus; targets ≥44 px."""
    with game(browser, 390, 844, True) as page:
        page.goto(url)
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        page.locator("#settings-open").focus()
        expect(page.locator("#settings-open")).to_be_focused()
        page.keyboard.press("Enter")
        expect(page.locator("#settings-dialog")).to_be_visible()
        expect(page.locator("#settings-close")).to_be_focused()
        # FR-31 adds the language switch first in the panel; the rest of the order is unchanged.
        page.keyboard.press("Tab")
        expect(page.locator("#settings-lang-ru")).to_be_focused()
        page.keyboard.press("Tab")
        page.keyboard.press("Tab")
        expect(page.locator("#settings-sound")).to_be_focused()
        page.keyboard.press("Space")
        expect(page.locator("#settings-sound")).to_have_attribute("aria-pressed", "false")
        page.keyboard.press("Escape")
        expect(page.locator("#settings-dialog")).to_be_hidden()
        expect(page.locator("#settings-open")).to_be_focused()
        assert page.locator("#settings-open").get_attribute("aria-label") == "Настройки: язык, звук и движение"
        # One finger: the game answers immediately after the panel closed.
        page.locator("#generate").tap()
        page.wait_for_function("() => document.getElementById('energy').textContent === '59'")
        # Every control in the panel is a finger-sized target with real text.
        page.locator("#settings-open").tap()
        for selector in ("#settings-close", "#settings-lang-ru", "#settings-lang-en", "#settings-sound", "#settings-motion", "#settings-volume"):
            box = page.locator(selector).bounding_box()
            assert box and min(box["width"], box["height"]) >= 44, (selector, box)
            assert page.locator(selector).is_visible()
        page.locator("#settings-close").tap()
        expect(page.locator("#settings-dialog")).to_be_hidden()
        print("PASS keyboard open/close with focus return, one-tap reopen, ≥44 px controls", flush=True)


def player_context(browser, width, height, *, record_video=False):
    """Same shape as e2e.game(), but with the system asking for no reduced motion, so
    the stored preference — not matchMedia — decides what the test observes."""
    return browser.new_context(
        viewport={"width": width, "height": height}, device_scale_factor=1,
        has_touch=True, is_mobile=True, reduced_motion="no-preference",
        **({"record_video_dir": str(OUT / "settings-video"), "record_video_size": {"width": width, "height": height}} if record_video else {}),
    )


def persistence_and_isolation(browser, url):
    """Preferences survive reload, live apart from progress, and damaged records use defaults."""
    context = player_context(browser, 390, 844)
    errors = []
    context.on("page", lambda p: p.on("pageerror", lambda e: errors.append(str(e))))
    page = context.new_page()
    try:
        page.add_init_script(INSTRUMENT)
        page.goto(url)
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        page.locator("#generate").click()
        revision = read_store(page, GAME_DB, "progress")["revision"]
        expect(page.locator("#message")).to_contain_text("Предмет создан")
        # Choose values a player would: volume 55, sound off, forced reduction.
        panel_open(page)
        # Settings never travel through #message: the action's own status line is untouched.
        action_message = page.locator("#message").inner_text()
        assert "Предмет создан" in action_message, action_message
        page.screenshot(path=str(OUT / "settings-390x844-open.png"), full_page=True)
        page.locator("#settings-volume").fill("55")
        page.locator("#settings-sound").click()
        page.locator("#settings-motion").click()
        assert page.locator("#message").inner_text() == action_message, page.locator("#message").inner_text()
        page.screenshot(path=str(OUT / "settings-390x844-changed.png"), full_page=True)
        page.locator("#settings-close").click()
        stored = read_store(page, PREFS_DB, "settings")
        assert stored == {"schema": 1, "sound": False, "volume": 55, "motion": "reduce", "language": "ru"}, stored
        # Settings are a separate record: the progress revision did not move for them.
        progress = read_store(page, GAME_DB, "progress")
        assert progress["revision"] == revision, progress["revision"]
        assert not any(key in progress for key in ("sound", "volume", "motion", "language", "preferences")), list(progress)
        # Reload: the choice is restored and already applied before the panel is opened.
        page.reload()
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        expect(page.locator("html")).to_have_attribute("data-motion", "reduce")
        assert read_store(page, PREFS_DB, "settings") == stored
        assert audio(page)["contexts"] == 0, "muted record must not build a graph"
        panel_open(page)
        expect(page.locator("#settings-sound")).to_have_text("Выключен")
        expect(page.locator("#settings-volume")).to_have_value("55")
        expect(page.locator("#settings-motion")).to_have_text("Включено")
        page.screenshot(path=str(OUT / "settings-390x844-applied.png"), full_page=True)
        page.locator("#settings-close").click()
        print("PASS preferences survive reload, sit apart from progress, and are applied early", flush=True)

        # Clearing progress must not touch settings.
        delete_database(page, GAME_DB)
        page.reload()
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        energy(page, 60)
        assert read_store(page, PREFS_DB, "settings") == stored
        expect(page.locator("html")).to_have_attribute("data-motion", "reduce")
        print("PASS deleting the progress record keeps every preference", flush=True)

        # A damaged preferences record falls back to defaults and never blocks the game.
        write_store(page, PREFS_DB, "settings", {"schema": 9, "sound": "loud", "volume": "big", "motion": 7})
        page.reload()
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        assert read_store(page, PREFS_DB, "settings")["schema"] == 9, "damaged record is not silently rewritten"
        expect(page.locator("html")).to_have_attribute("data-motion", "full")
        panel_open(page)
        expect(page.locator("#settings-sound")).to_have_text("Включён")
        expect(page.locator("#settings-volume")).to_have_value("70")
        page.locator("#settings-close").click()
        page.locator("#generate").click()
        page.wait_for_function("() => document.getElementById('energy').textContent === '59'")
        assert errors == [], errors
        print("PASS damaged preferences use defaults without touching progress or blocking play", flush=True)
    finally:
        context.close()


def narrow(browser, url):
    """320×740 and ×1.5 text: the panel stays inside the viewport, nothing is clipped."""
    with game(browser, 320, 740, True) as page:
        page.goto(url)
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        page.locator("#settings-open").click()
        expect(page.locator("#settings-dialog")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.screenshot(path=str(OUT / "settings-320x740-open.png"), full_page=True)
        page.evaluate("""() => {
            for (const el of document.querySelectorAll('#settings-dialog, #settings-dialog *')) {
                if (!el.textContent.trim() && el.tagName !== 'INPUT') continue;
                const size = parseFloat(getComputedStyle(el).fontSize);
                el.style.fontSize = (size * 1.5) + 'px';
            }
        }""")
        page.wait_for_timeout(120)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        fit = page.evaluate("""() => {
            const dialog = document.getElementById('settings-dialog');
            const box = dialog.getBoundingClientRect();
            const clipped = [...dialog.querySelectorAll('button, label, output, p, h2, span')]
                .filter(el => el.scrollWidth > el.clientWidth + 1)
                .map(el => el.id || el.textContent.slice(0, 24));
            return {left: box.left, right: box.right, width: innerWidth, clipped};
        }""")
        assert fit["left"] >= 0 and fit["right"] <= fit["width"] + 0.5, fit
        assert fit["clipped"] == [], fit
        # Not only "no overflow": a text block must not collapse into a narrow column next to a
        # button. The intro paragraph has to use most of the dialog width, not ~half of it.
        columns = page.evaluate("""() => {
            const dialog = document.getElementById('settings-dialog');
            const usable = dialog.clientWidth - 2 * parseFloat(getComputedStyle(dialog).paddingLeft);
            // Only running text is judged: a short label like «Звук» is legitimately narrow.
            return [...dialog.querySelectorAll('p')]
                .filter(el => el.textContent.trim().length > 40)
                .map(el => ({
                    id: el.id || el.className || el.textContent.slice(0, 20),
                    ratio: el.getBoundingClientRect().width / usable}));
        }""")
        narrow_columns = [c for c in columns if c["ratio"] < 0.7]
        assert narrow_columns == [], narrow_columns
        # A wrapped heading must stay a whole word, never a broken syllable.
        title = page.locator("#settings-title").inner_text().strip()
        assert title == "Настройки", title
        for selector in ("#settings-close", "#settings-sound", "#settings-motion"):
            text = page.locator(selector).inner_text()
            assert text and page.locator(selector).is_visible(), selector
        page.screenshot(path=str(OUT / "settings-320x740-text150.png"), full_page=True)
        print(f"PASS 320 px and ×1.5 text: panel inside {fit['width']} px, no clipped labels, "
              f"no text column narrower than 70% ({min(c['ratio'] for c in columns):.2f} min)", flush=True)


def panel_separate_from_gameplay(browser, url):
    """The panel is a dialog, never a gate: closing it leaves the next move ready."""
    context = player_context(browser, 390, 844)
    page = context.new_page()
    try:
        page.goto(url)
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        energy(page, 60)
        page.locator("#settings-open").click()
        expect(page.locator("#settings-dialog")).to_be_visible()
        assert page.locator("dialog[open]").count() == 1
        page.locator("#settings-close").click()
        expect(page.locator("#settings-dialog")).to_be_hidden()
        expect(page.locator("dialog[open]")).to_have_count(0)
        # The very next action is a normal game move, not a retry of the panel.
        page.locator("#generate").click()
        page.wait_for_function("() => document.getElementById('energy').textContent === '59'")
        page.locator('[data-cell="0"]').press("Enter")
        page.locator('[data-cell="1"]').press("Enter")
        expect(page.locator("#order")).to_be_enabled()
        page.locator("#order").click()
        coins(page, 12)
        print("PASS closing the panel leaves one dialog, the game answers the next action", flush=True)
    finally:
        context.close()


def video_flow(browser, url):
    """One continuous recording, no reload: change settings by real controls, then play.
    Reloads restart a Playwright recording, so the reload path is covered by its own
    screenshots and assertions instead of being asked of the video. The recording is
    published under a stable name so the review pack needs no guessing."""
    video_dir = OUT / "settings-video"
    video_dir.mkdir(parents=True, exist_ok=True)
    before = set(video_dir.iterdir())
    context = player_context(browser, 390, 844, record_video=True)
    page = context.new_page()
    try:
        page.add_init_script(INSTRUMENT)
        page.goto(url)
        expect(page.locator("#app")).not_to_have_attribute("inert", "")
        energy(page, 60)
        # Show the starting state, then change all three settings the way a player would.
        panel_open(page)
        page.wait_for_timeout(700)
        page.locator("#settings-volume").fill("40")
        page.wait_for_timeout(300)
        page.locator("#settings-sound").click()
        expect(page.locator("#settings-sound")).to_have_text("Выключен")
        page.wait_for_timeout(300)
        # Muting and unmuting by the same control proves the toggle both ways.
        page.locator("#settings-sound").click()
        expect(page.locator("#settings-sound")).to_have_text("Включён")
        page.wait_for_timeout(300)
        page.locator("#settings-volume").fill("60")
        page.locator("#settings-motion").click()
        expect(page.locator("#settings-motion")).to_have_text("Включено")
        page.wait_for_timeout(900)
        page.locator("#settings-close").click()
        expect(page.locator("#settings-dialog")).to_be_hidden()
        page.wait_for_timeout(400)
        # With sound and reduced motion applied, a real order still works.
        page.locator('[data-cell="0"]').press("Enter")
        page.locator('[data-cell="1"]').press("Enter")
        expect(page.locator("#order")).to_be_enabled()
        page.locator("#order").click()
        coins(page, 12)
        page.wait_for_timeout(600)
        # And the refusal cue path, plus the panel reopening with the stored values.
        page.locator('[data-cell="2"]').press("Enter")
        page.locator('[data-cell="7"]').press("Enter")
        expect(page.locator("#message")).to_contain_text("одинаковые")
        page.wait_for_timeout(700)
        page.locator("#settings-open").click()
        expect(page.locator("#settings-sound")).to_have_text("Включён")
        expect(page.locator("#settings-volume")).to_have_value("60")
        expect(page.locator("#settings-motion")).to_have_text("Включено")
        page.wait_for_timeout(1200)
        page.locator("#settings-close").click()
        page.wait_for_timeout(500)
        stats = audio(page)
        assert stats["contexts"] == 1 and stats["oscillators"], stats
        print("PASS continuous recording: settings changed, order and refusal played, values kept", flush=True)
    finally:
        context.close()
        fresh = [p for p in video_dir.iterdir() if p not in before]
        assert len(fresh) == 1, fresh
        shutil.copy2(fresh[0], OUT / "settings-and-motion.webm")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with serve() as url, sync_playwright() as playwright:
        executable = os.getenv("CHROMIUM_PATH")
        launch = {"executable_path": executable} if executable else {}
        browser = playwright.chromium.launch(**launch)
        try:
            sound_off_creates_nothing(browser, url)
            sound_on_plays(browser, url)
            motion_choice(browser, url)
            keyboard_and_targets(browser, url)
            panel_separate_from_gameplay(browser, url)
            persistence_and_isolation(browser, url)
            narrow(browser, url)
            video_flow(browser, url)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
