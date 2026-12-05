"""Assert presentation-only commit animations through actual browser UI actions."""
import os
from playwright.sync_api import sync_playwright, expect
from e2e import serve

def motion_flow(browser, url):
    page=browser.new_page(viewport={"width":390,"height":844},reduced_motion="no-preference")
    errors=[]
    page.on("pageerror",lambda error:errors.append(str(error)))
    page.goto(url)
    expect(page.locator("#app")).not_to_have_attribute("inert","")
    # Sample actual document animations on browser frames. An animation may finish
    # while the test driver checks another target, especially on slower CI workers.
    page.evaluate("""() => {
        const seen = new WeakSet();
        window.renderedFeedback = [];
        function sample() {
            for (const animation of document.getAnimations()) {
                if (!animation.id.startsWith('tea-feedback:') || seen.has(animation)) continue;
                seen.add(animation);
                window.renderedFeedback.push({target: animation.effect.target, id: animation.id});
            }
            requestAnimationFrame(sample);
        }
        requestAnimationFrame(sample);
    }""")
    def animated(selector, kind, count=1):
        page.wait_for_function("""([selector,kind,count]) =>
            window.renderedFeedback.filter(e => e.id === 'tea-feedback:'+kind &&
                e.target.matches(selector)).length === count""", arg=[selector,kind,count])
    page.locator("#generate").click()
    expect(page.locator("#energy")).to_have_text("59")
    animated('[data-cell="3"] [data-art="leaf"]',"spawn")
    animated("#energy","hud")
    page.locator('[data-cell="0"]').press("Enter")
    page.locator('[data-cell="1"]').press("Enter")
    expect(page.locator("#order")).to_be_enabled()
    page.locator("#order").click()
    expect(page.locator("#coins")).to_have_text("12")
    animated(".order-panel","reward")
    animated("#coins","hud")
    page.locator("#tab-room").click()
    page.locator("#repair").click()
    expect(page.locator("#room-scene")).to_have_attribute("data-stage","1")
    animated("#room-scene","repair")
    animated("#tab-board","unlock")
    animated(".story","dialogue")
    page.locator("#next-dialogue").click()
    animated(".story","dialogue",2)
    page.emulate_media(reduced_motion="reduce")
    page.wait_for_timeout(600)
    page.locator("#next-dialogue").click()
    expect(page.locator("#next-dialogue")).to_be_hidden()
    page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
    animated(".story","dialogue",2)
    assert not page.locator(".story").evaluate("el=>el.getAnimations().some(a=>a.id==='tea-feedback:dialogue')")
    assert not errors,errors
    print("PASS committed spawn (actual cell 3), energy/coins HUD, order, repair, unlock tab, dialogue, reduced-motion")
    page.close()

def main():
    with serve() as url,sync_playwright() as playwright:
        browser=playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        try:
            motion_flow(browser,url)
        finally:
            browser.close()

if __name__=="__main__":
    main()
