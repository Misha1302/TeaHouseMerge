# ADR-001 — Presentation renderer (PROVISIONAL)

All three adapters share the synthetic 4×4 fixture, immutable Session snapshot, IndexedDB transactions and accessible React input/HUD. The DOM adapter positions images. Phaser and PixiJS render the same artwork into WebGL canvases. Only the presentation layer imports the renderer libraries. The fallback at `/` remains available for the independent browser suite.

Run `python3 scripts/renderer_benchmark.py --seconds 120` after `npm ci` and Playwright setup. Each renderer receives the same invalid/valid drop, generation, order and reload sequence. The room has 200 sprites, 20 animated, plus 10 overlays. Record browser/backend, hardware, rAF intervals, source SHA, and screenshots. See `02_ARCHITECTURE.md` for decision criteria.

Phaser remains the provisional candidate for scene/camera/tween lifecycle. An Android/iOS device comparison with the same workload, context restoration, input reliability and real room content remains open. Production selection and mass asset production require those results.
