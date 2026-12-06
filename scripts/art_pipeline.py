#!/usr/bin/env python3
"""Reproducible production candidate raster build; no runtime image-generation dependency."""
import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageOps, __version__ as pillow_version

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "assets/art/source"
OUTPUT = ROOT / "public/art"
IDS = ("leaf", "cup", "pot", "tea-tray", "tea-set", "flour", "dough", "bun", "pastry", "cake", "basket", "steamer")
NAMES = ("Чайные листья", "Чашка чая", "Чайник", "Чайный поднос", "Чайный сервиз", "Мука", "Тесто", "Булочка", "Цветочное печенье", "Праздничный торт", "Чайная корзина", "Пароварка")
TILE, PADDING = 256, 12
ALPHA_NOISE_MAX = 6

def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()

def validate_tile(tile, name):
    alpha = tile.getchannel("A")
    box = alpha.getbbox()
    if not box or alpha.histogram()[0] == TILE * TILE:
        raise ValueError(f"{name}: empty")
    if min(box[0], box[1], TILE - box[2], TILE - box[3]) < PADDING - 2:
        raise ValueError(f"{name}: clipping or missing padding {box}")
    if sum(alpha.histogram()[128:]) < 1000:
        raise ValueError(f"{name}: no substantial subject")

def atlas(source, output):
    image = Image.open(source)
    if image.mode != "RGBA" or image.size != (1536, 1024):
        raise ValueError(f"Unexpected atlas source: {image.mode} {image.size}")
    # The row gutters are hand located on the ORIGINAL generated art, not guessed
    # from equal source cells. In particular the tier-5 canopy starts near y342.
    xs, ys = (0, 384, 768, 1152, 1536), (0, 330, 681, 1024)
    result = Image.new("RGBA", (TILE * 4, TILE * 3))
    for i, item in enumerate(IDS):
        x, y = i % 4, i // 4
        crop = image.crop((xs[x], ys[y], xs[x+1], ys[y+1]))
        alpha = crop.getchannel("A")
        # Remove only negligible alpha (<=2.4% opacity), preserve visible edge gradation.
        clean = alpha.point(lambda value: 0 if value <= ALPHA_NOISE_MAX else value)
        bbox = clean.getbbox()
        if not bbox or min(bbox[0], bbox[1], crop.width - bbox[2], crop.height - bbox[3]) < 1:
            raise ValueError(f"{item}: subject empty or touches source boundary: {bbox}")
        crop.putalpha(clean)
        sprite = crop.crop(bbox)
        sprite.thumbnail((TILE - PADDING * 2, TILE - PADDING * 2), Image.Resampling.LANCZOS)
        # Use paste without an alpha mask; otherwise alpha would be multiplied twice.
        tile = Image.new("RGBA", (TILE, TILE))
        tile.paste(sprite, ((TILE - sprite.width)//2, (TILE - sprite.height)//2))
        validate_tile(tile, item)
        result.paste(tile, (x*TILE, y*TILE))
    result.save(output, format="WEBP", lossless=True, method=6)
    with Image.open(output) as verified:
        if verified.mode != "RGBA" or verified.size != result.size:
            raise ValueError("Atlas lost alpha or dimensions")
        for i, name in enumerate(IDS):
            x, y = i%4*TILE, i//4*TILE
            validate_tile(verified.crop((x, y, x+TILE, y+TILE)), name)

def decorations(source, output):
    # The scene anchors each object by its base; fit all three to a common baseline.
    image = Image.open(source)
    if image.mode != "RGBA" or image.width != 3 * image.height:
        raise ValueError("Decorations require three square RGBA cells")
    size, padding = 384, 10
    result = Image.new("RGBA", (3 * size, size))
    for index in range(3):
        side = image.height
        subject = image.crop((index * side, 0, (index + 1) * side, side))
        subject.putalpha(subject.getchannel("A").point(lambda a: 0 if a <= ALPHA_NOISE_MAX else a))
        bounds = subject.getchannel("A").getbbox()
        if not bounds or min(bounds[0], bounds[1], side-bounds[2], side-bounds[3]) < 1:
            raise ValueError(f"Clipped decoration in slot {index}")
        subject = subject.crop(bounds)
        subject.thumbnail((size-2*padding, size-2*padding), Image.Resampling.LANCZOS)
        result.paste(subject, (index*size+(size-subject.width)//2, size-padding-subject.height))
    result.save(output, format="WEBP", quality=91, method=6)

def webp(image, output, limit, square=False):
    image = ImageOps.exif_transpose(image).convert("RGB")
    if square:
        image = ImageOps.fit(image, (limit, limit), method=Image.Resampling.LANCZOS, centering=(.5, .35))
    else:
        image.thumbnail((limit, limit), Image.Resampling.LANCZOS)
    image.save(output, format="WEBP", quality=88, method=6)
    with Image.open(output) as verified:
        verified.load()
        if min(verified.size) < 200 or max(verified.size) > limit:
            raise ValueError(f"Invalid dimensions in {output}: {verified.size}")

def build(out, allow_missing=False):
    out.mkdir(parents=True, exist_ok=True)
    entries = []
    def add(src, filename, role, transform, dimensions=None):
        file = SOURCE / src
        if not file.exists():
            if allow_missing:
                print(f"NOT_BUILT (missing input): {src}")
                return
            raise FileNotFoundError(file)
        path = out / filename
        transform(file, path)
        if dimensions is None:
            with Image.open(path) as im:
                dimensions = list(im.size)
        entries.append(dict(path=f"public/art/{filename}", source=f"assets/art/source/{src}",
                            sourceSha256=digest(file), sha256=digest(path), bytes=path.stat().st_size,
                            dimensions=list(dimensions), role=role, author="ImageGen (OpenAI), project-directed original concept",
                            origin="Generated in TeaHouseMerge art iteration 2026-12-05; no external game assets supplied",
                            placeholder=False, rightsStatus="PENDING_OWNER_AND_LEGAL_REVIEW"))
    add("decor.png", "decor.webp", "Three tabletop decorations: vase, bonsai, crane", decorations)
    add("items.png", "items.webp", "12 item sprites, rows: "+", ".join(IDS), atlas)
    add("host.png", "host.webp", "Original tea host portrait", lambda f,p:webp(Image.open(f),p,384,True))
    for stage,src in enumerate(("room0.png","room1.png","room2.png","room.png")):
        add(src, f"room{stage}.webp", f"Original room visual at renovation stage {stage}", lambda f,p:webp(Image.open(f),p,1200))
    add("table.png", "table.webp", "Original decorative wood board frame and tabletop", lambda f,p:webp(Image.open(f),p,720))
    for i,name in enumerate(("han","lin")):
        def portrait(f,p):
            im=Image.open(f)
            if im.width < im.height or im.width%2:
                raise ValueError("Guest source expected two portraits in side-by-side even-width image")
            half=im.width//2
            webp(im.crop((i*half,0,(i+1)*half,im.height)),p,384,True)
        add("guests.png",f"{name}.webp",f"Original guest portrait: {name}",portrait)
    # Two additional guests are hand-authored vector portraits: the raster generation
    # service was unavailable (credential rejected), so the method changed rather than
    # shipping recoloured copies of an existing face. Labelled as interim art.
    for name, role in (("yun","Interim vector guest portrait: Yun, village herbalist"),
                       ("bo","Interim vector guest portrait: Bo, boatman from the wharf")):
        def vector(f,p):
            text=f.read_text(encoding="utf-8")
            if not text.lstrip().startswith("<svg") or 'viewBox="0 0 384 384"' not in text:
                raise ValueError(f"{name}: expected a 384x384 SVG document")
            p.write_text(text,encoding="utf-8")
        add(f"{name}.svg",f"{name}.svg",role,vector,dimensions=(384,384))
        entries[-1].update(author="Authored by hand in this repository (vector)", placeholder=True,
                           origin="Authored in TeaHouseMerge client iteration 2026-12-06; no external image assets used")
    css = [".item-art { display: inline-block; aspect-ratio: 1; background-image: url('./items.webp'); background-repeat: no-repeat; background-size: 400% 300%; flex-shrink: 0; }"]
    for i,item in enumerate(IDS):
        css.append(f'[data-art="{item}"] {{ background-position: {(i%4)*100/3:.6f}% {(i//4)*50}% ; }}')
    (out/"items.css").write_text("\n".join(css)+"\n",encoding="utf-8")
    concept = ROOT / "docs/art/concepts.webp"
    review_assets = [{"path":"docs/art/concepts.webp","sha256":digest(concept),"bytes":concept.stat().st_size,"dimensions":list(Image.open(concept).size),"role":"Exploratory three-direction concept sheet, not runtime art","author":"ImageGen (OpenAI), project-directed original concept","origin":"Generated in TeaHouseMerge art iteration 2026-12-05; no external game assets supplied","rightsStatus":"PENDING_OWNER_AND_LEGAL_REVIEW"}]
    (out/"manifest.json").write_text(json.dumps({"schema":1,"reviewAssets":review_assets,"pillowVersion":pillow_version,"atlas":{"columns":4,"rows":3,"tile":TILE,"padding":PADDING,"alphaNoiseMax":ALPHA_NOISE_MAX,"ids":list(IDS)},"assets":entries,"generatedCss":{"path":"public/art/items.css","sha256":digest(out/"items.css")}},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify",action="store_true",help="rebuild and compare outputs byte-for-byte without writing")
    parser.add_argument("--allow-missing",action="store_true",help="explicit draft mode for ongoing generation; not a final gate")
    args=parser.parse_args()
    with TemporaryDirectory() as tmp:
        out=Path(tmp)
        build(out,args.allow_missing)
        if args.verify:
            expect={p.name for p in out.iterdir()}
            actual={p.name for p in OUTPUT.iterdir() if p.is_file()}
            if expect != actual:
                raise ValueError(f"Output inventory differs: missing={expect-actual}, unexpected={actual-expect}")
            for p in out.iterdir():
                if digest(p) != digest(OUTPUT/p.name):
                    raise ValueError(f"Output is stale: {p.name}")
            print(f"PASS: {len(expect)} generated files reproducible")
        else:
            OUTPUT.mkdir(parents=True,exist_ok=True)
            for p in out.iterdir(): (OUTPUT/p.name).write_bytes(p.read_bytes())
            print(f"Built {len(list(out.iterdir()))} outputs")

if __name__=="__main__": main()
