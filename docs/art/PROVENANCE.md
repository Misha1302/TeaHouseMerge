# Original art provenance & deterministic pipeline

Project-directed original ImageGen (OpenAI) raster illustrations generated in this TeaHouseMerge session on 2026-12-05; no assets copied from reference or commercial comparators. Art direction and project-specific prompts led to original silhouettes, people and environment. Rights status: **PENDING_OWNER_AND_LEGAL_REVIEW**; no assertion of exclusive copyright, trademark clearance, or release approval.

Inputs under `assets/art/source/`: `items.png` (12 original objects), `host.png` (portrait), `guests.png` (two original portraits, Han/Lin), `room0.png`, `room1.png`, `room2.png`, `room.png` (stages 0–3), and `table.png` (decorative wooden tabletop at 720px output). Runtime files under `public/art/`. `public/art/manifest.json` lists source and output hashes, dimensions, bytes, role and rights status. CSS is generated, not hand-edited.

Reproduce with Python 3, Pillow 12.3.0:

```sh
python3 scripts/art_pipeline.py
python3 scripts/art_pipeline.py --verify
npm run build
```

The normal build is strict about required inputs. Draft-only `--allow-missing` is explicit and not a passing gate. The tool removes alpha near zero (<=6/255), checks no content touches source slice edges, fits each aspect-preserving sprite into a padded 256×256 transparent cell, and reopens the 1024×768 lossless WebP for per-cell validation. Room/portrait candidates are optimized WebP. Output files are rebuilt via temporary directory; verification compares byte hashes and complete file inventory. The gallery at `/gallery.html` renders the same generated resources and offers three sprite scales. No image-generation dependency at runtime. Image quality, continuity, readability and legal status remain human checks, not implied by hash validation.

The earlier [three-direction concept sheet](concepts.webp) is an ImageGen (OpenAI) original project-directed visual exploration, produced 2026-12-05, 2172×724, SHA-256 `57baa0d08ba2a4019c131fd2724d4a07be00da293514c72af5affa00f3d5ce55`. It is not runtime art; its rights status is PENDING_OWNER_AND_LEGAL_REVIEW, with separate `reviewAssets` provenance entry in the manifest. No existing-game artwork was supplied.

QA on 2026-12-05: `python3 scripts/art_pipeline.py --verify` PASS (11 generated files, Pillow 12.3.0). Separate local static gallery served actual source HTML and runtime files. Desktop Chromium 143/Playwright: portrait 390×844, desktop 1024×900; eight image elements decoded, twelve sprites and atlas sizing verified, 44/96/160 px toggle checked, no overflow or response/page errors. Actual gallery screenshots visually reviewed: [portrait normal](qa/gallery-390-normal.png), [desktop normal](qa/gallery-1024-normal.png); [portrait small](qa/gallery-390-small.png), [desktop small](qa/gallery-1024-small.png). Normal contact review found no visible clipping or misplaced sprite; final room images have consistent broad viewpoint and distinct stages but not pixel-aligned geometry. These are illustrations, not an isometric interactive scene. Repeat built-app gallery test using `python3 tests/art_gallery.py` after npm build.

Motion preview: the gallery explicitly invokes the same immediate presentation-only keyframe effects as committed gameplay, with reduced-motion suppression and no progress mutation. The effects live in `src/presentation/feedback.ts`; gameplay supplies old and committed immutable snapshots. Actual media behavior is checked in `tests/art_gallery.py`; it is not a timing benchmark. Hidden-board unlock highlights the visible tab during room restoration, then the board displays its already-unlocked cell on return.

Motion QA, 2026-12-05: real Chromium checks passed for both gallery widths (8 images, 12 atlas positions, three scales, six active feedback previews and reduced-motion suppression). Separate actual gameplay flow against a temporarily compiled static build verified spawned leaf in cell index 3, changed energy/coins, order reward, repaired scene, unlock tab and dialogue animation IDs after committed actions; the second dialogue advance completed with no added animation in reduced-motion mode. Reproduce after build using `python3 tests/feedback_e2e.py`. These assertions check effect wiring, not physical-device motion quality/latency.

`decor.png` is an additional original ImageGen illustration commissioned in the same session. The build aligns three cutouts to a common bottom pivot in 384 px slots for placement on the restored counter. The alpha, scale, provenance and release review follow the same manifest.
