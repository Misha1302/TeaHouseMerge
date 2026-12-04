"""Real Chromium WebGL loss/restore with visual, input and IndexedDB oracles."""
import base64
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from e2e import CLOCK, cell, drag, serve, stored_progress

OUT = Path(os.environ.get("EVIDENCE_DIR", "evidence")) / "renderer-recovery"


def canvas_pixels(page, path):
    """Read actual compositor output, not a GL buffer already cleared after present."""
    png = page.locator(".spike-layer canvas").screenshot(path=path)
    return page.evaluate("""async png => {
        const image = new Image();
        image.src = 'data:image/png;base64,' + png;
        await image.decode();
        const canvas = document.createElement('canvas');
        canvas.width = image.width;
        canvas.height = image.height;
        const ctx = canvas.getContext('2d');
        ctx.drawImage(image, 0, 0);
        const { data } = ctx.getImageData(0, 0, canvas.width, canvas.height);
        return Array.from({length: 3}, (_, index) => {
            let leaves = 0, cups = 0;
            for (let y = 0; y < canvas.height / 4; y++) {
                for (let x = Math.ceil(canvas.width * index / 4);
                    x < canvas.width * (index + 1) / 4; x++) {
                    const offset = (y * canvas.width + x) * 4;
                    const [r,g,b] = data.subarray(offset, offset + 3);
                    if (Math.abs(r-120)<5 && Math.abs(g-166)<5 && Math.abs(b-106)<5) leaves++;
                    if (Math.abs(r-168)<5 && Math.abs(g-215)<5 && Math.abs(b-206)<5) cups++;
                }
            }
            return {leaves, cups};
        });
    }""", base64.b64encode(png).decode())


def snapshot(page):
    return page.evaluate("window.rendererSpike.getSnapshot()")


def check_recovery(browser, url, renderer, touch):
    context = browser.new_context(viewport={"width": 390, "height": 844},
                                  device_scale_factor=1, has_touch=touch,
                                  is_mobile=touch, reduced_motion="reduce")
    try:
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.clock.set_fixed_time(CLOCK)
        page.goto(f"{url}/renderer.html?renderer={renderer}&mode=board")
        page.wait_for_function("window.rendererSpike?.backend === 'webgl'")
        initial = snapshot(page)
        assert stored_progress(page) == initial
        pixels = canvas_pixels(page, OUT / f"{renderer}-before.png")
        assert pixels[0]["leaves"] > 30 and pixels[1]["leaves"] > 30, pixels

        # Use the actual renderer's live context, require native loss and restore
        # events, and verify the context is genuinely lost between transitions.
        page.evaluate("""() => {
            const canvas = document.querySelector('.spike-layer canvas');
            const gl = canvas.getContext('webgl2') || canvas.getContext('webgl');
            if (!gl) throw Error('No WebGL context');
            const ext = gl.getExtension('WEBGL_lose_context');
            if (!ext) throw Error('WEBGL_lose_context unsupported');
            const recovery = window.recovery = {gl, ext, lost: 0, restored: 0};
            canvas.addEventListener('webglcontextlost', () => recovery.lost++);
            canvas.addEventListener('webglcontextrestored', () => recovery.restored++);
            ext.loseContext();
        }""")
        page.wait_for_function("window.recovery.lost === 1 && window.recovery.gl.isContextLost()")
        lost_pixels = canvas_pixels(page, OUT / f"{renderer}-lost.png")
        assert lost_pixels[0]["leaves"] == lost_pixels[1]["leaves"] == 0, lost_pixels
        assert snapshot(page) == stored_progress(page) == initial
        page.evaluate("window.recovery.ext.restoreContext()")
        page.wait_for_function("window.recovery.restored === 1 && !window.recovery.gl.isContextLost()")
        # No input requested yet: a static board must redraw itself on restore.
        recovered = canvas_pixels(page, OUT / f"{renderer}-restored.png")
        assert recovered == pixels, (pixels, recovered)
        assert snapshot(page) == stored_progress(page) == initial

        drag(page, 0, 1, touch)
        expect(cell(page, 0)).to_have_attribute("aria-label", "1: Пусто")
        expect(cell(page, 1)).to_have_attribute("aria-label", "2: Чашка чая")
        merged = snapshot(page)
        assert merged["revision"] == initial["revision"] + 1
        merged_pixels = canvas_pixels(page, OUT / f"{renderer}-merged.png")
        assert merged_pixels[0]["leaves"] == 0 and merged_pixels[1]["cups"] > 30, merged_pixels
        assert stored_progress(page) == merged
        # A second loss while the board changes must repaint the newest
        # committed scene, not the image cached before the interruption.
        page.evaluate("window.recovery.ext = window.recovery.gl.getExtension('WEBGL_lose_context'); window.recovery.ext.loseContext()")
        page.wait_for_function("window.recovery.lost === 2 && window.recovery.gl.isContextLost()")
        page.locator("#generate").click()
        expect(page.locator("#energy")).to_have_text("7")
        page.locator("#order").click()
        expect(page.locator("#coins")).to_have_text("12")
        completed = snapshot(page)
        assert completed["revision"] == initial["revision"] + 3
        assert stored_progress(page) == completed
        page.evaluate("window.recovery.ext.restoreContext()")
        page.wait_for_function("window.recovery.restored === 2 && !window.recovery.gl.isContextLost()")
        after_second = canvas_pixels(page, OUT / f"{renderer}-restored-again.png")
        assert after_second[0]["leaves"] > 30 and after_second[1]["cups"] == 0, after_second
        assert snapshot(page) == stored_progress(page) == completed
        page.reload()
        page.wait_for_function("window.rendererSpike?.backend === 'webgl'")
        assert snapshot(page) == stored_progress(page) == completed
        reloaded = canvas_pixels(page, OUT / f"{renderer}-reloaded.png")
        assert reloaded[0]["leaves"] > 30 and reloaded[1]["cups"] == 0, reloaded
        assert not errors, errors
        print(f"PASS {renderer}: loss/restore, before={pixels}, restored={recovered}, merged={merged_pixels}, second restore={after_second}, IndexedDB revision={completed['revision']}", flush=True)
    finally:
        context.close()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with serve() as url, sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        try:
            print(f"Chromium {browser.version}", flush=True)
            for renderer, touch in (("phaser", False), ("pixi", True)):
                check_recovery(browser, url, renderer, touch)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
