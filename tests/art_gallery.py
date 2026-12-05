"""Browser audit of built art gallery (not a claim of user/device acceptance)."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from e2e import serve

OUT = Path(os.environ.get("ART_GALLERY_EVIDENCE", "evidence/art-gallery"))

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    with serve() as base, sync_playwright() as playwright:
        browser=playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        for width,height in [(390,844),(1024,900)]:
            page=browser.new_page(viewport={"width":width,"height":height})
            errors=[]
            page.on("pageerror",lambda error:errors.append(str(error)))
            page.on("response",lambda response:errors.append(f"{response.status} {response.url}") if response.status>=400 else None)
            page.goto(base+"/gallery.html")
            page.wait_for_load_state("networkidle")
            manifest_response=page.request.get(base+"/art/manifest.json")
            assert manifest_response.ok
            manifest=manifest_response.json()
            expected_images={entry["path"].removeprefix("public") for entry in manifest["assets"] if entry["path"] != "public/art/items.webp"}
            assert set(page.locator("img").evaluate_all("els=>els.map(img=>img.getAttribute('src'))"))==expected_images
            assert page.locator("img").count()==len(expected_images)
            assert page.locator("img").evaluate_all("items=>items.every(img=>img.complete&&img.naturalWidth>0)")
            sprites=page.locator(".item-art")
            assert sprites.count()==12
            expect(sprites.first).to_have_css("background-size","400% 300%")
            positions=sprites.evaluate_all("els=>els.map(el=>getComputedStyle(el).backgroundPosition)")
            assert len(set(positions))==12
            for name,size in [("small",44),("normal",96),("large",160)]:
                page.locator("#"+name).check()
                expect(sprites.first).to_have_css("width",f"{size}px")
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                if name!="large":
                    page.screenshot(path=OUT/f"gallery-{width}-{name}.png",full_page=True)
            assert not errors,errors
            page.close()
            print(f"PASS {width}x{height}: {len(expected_images)} loaded images, atlas 12 positions, 3 scales, no overflow")
        browser.close()

if __name__=="__main__": main()
