"""Measure the illustrated entry point at real raster scales in desktop Chromium."""
import hashlib
import json
import os
import subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from e2e import serve

def main():
    out = Path(os.getenv("RASTER_OUT", "evidence/campaign-raster"))
    out.mkdir(parents=True, exist_ok=True)
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    if subprocess.check_output(["git", "status", "--porcelain"], text=True).strip():
        raise RuntimeError("Use a clean checkout for revision-bound evidence")
    rows = []
    with serve() as url, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        for width, height, dpr in [(320,740,3),(390,844,2)]:
            context = browser.new_context(viewport={"width":width,"height":height},
                device_scale_factor=dpr, has_touch=True, is_mobile=True)
            page = context.new_page()
            page.goto(url)
            expect(page.locator("#app")).not_to_have_attribute("inert","")
            page.wait_for_load_state("networkidle")
            # Ensure images are decoded rather than infer quality from a successful HTTP response.
            metrics = page.evaluate("""async () => {
                const entries=performance.getEntriesByType('resource');
                const images=entries.filter(e=>new URL(e.name).pathname.endsWith('.webp'));
                const decoded=[];
                for (const entry of images) {
                    const image = new Image(); image.src=entry.name;
                    await image.decode();
                    decoded.push({asset:new URL(entry.name).pathname, pixels:[image.naturalWidth,image.naturalHeight], bytes:entry.encodedBodySize});
                }
                const cell=document.querySelector('[data-cell="0"] .item-art').getBoundingClientRect();
                return {dpr:devicePixelRatio, cellDevicePixels:cell.width*devicePixelRatio, decoded,
                    encodedResourceBytes:entries.reduce((s,e)=>s+e.encodedBodySize,0),
                    paints:performance.getEntriesByType('paint').map(p=>({name:p.name,ms:p.startTime}))};
            }""")
            assert metrics["dpr"] == dpr and 0 < metrics["cellDevicePixels"] <= 256, metrics
            assert {a["asset"] for a in metrics["decoded"]} >= {"/art/host.webp","/art/items.webp","/art/table.webp"}
            file = out / f"board-{width}-dpr{dpr}.png"
            page.screenshot(path=file)
            rows.append(dict(viewport=[width,height], file=file.name,
                sha256=hashlib.sha256(file.read_bytes()).hexdigest(), **metrics))
            context.close()
        (out/"raster.json").write_text(json.dumps(dict(revision=revision, browser=browser.version,
            scope="Desktop Chromium raster; cold page contexts on loopback; diagnostic paint timings, no physical-device claim",
            results=rows), indent=2)+"\n")
        browser.close()

if __name__ == "__main__":
    main()
