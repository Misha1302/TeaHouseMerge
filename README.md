# TeaHouseMerge / «Чайный сад»

Independent code-first 2D game project, targeted behavioral equivalence to Merge Teahouse using original content. The playable visual candidate includes an original illustrated two-chain campaign and a restored tea shop. Owner art approval, full campaign and release gates are open. No Unity. Phaser + React, PixiJS + React and DOM share the synthetic fixture, reducer, Session and IndexedDB SavePort. The renderer experiment has its own entry point. The first illustrated chapter uses DOM. ADR-001 retains Phaser + React as the reversible option for heavier world scenes; the physical-device gate is open.

[Играбельный визуальный кандидат: реальные экраны, видео и решение владельца](docs/visual-audit/review-cee6249/OWNER_RU.md).

[Новые клиенты Юнь и Бо: кадры, запись старого сохранения и статус проверок на 18f6736](docs/visual-audit/review-18f6736/OWNER_RU.md).

[Уровни и опыт: кадры, запись главы и открытия на 8969630](docs/visual-audit/review-8969630/OWNER_RU.md).

[Настройки, звук и доступность: панель, сигналы и reduced motion на ecd03fe](docs/visual-audit/review-ecd03fe/OWNER_RU.md).

[Надёжность ввода и проверок: VIS-12/13/14 на 9a7b3f8](docs/visual-audit/review-9a7b3f8/OWNER_RU.md).

[Локализация RU/EN: переключение языка, кадры и запись на 9ba1901](docs/visual-audit/review-9ba1901/OWNER_RU.md).

[Энергия: причина отказа и время восстановления на 4e24950](docs/visual-audit/review-4e24950/OWNER_RU.md).

[Чайная: своя подсказка вместо реплики-условия на ba38891](docs/visual-audit/review-ba38891/OWNER_RU.md).

[Повреждённое сохранение: тупик стал выходом на 5cf999a](docs/visual-audit/review-5cf999a/OWNER_RU.md).

[Сбой записи посреди игры: совет стал выполнимым на 42226db](docs/visual-audit/review-42226db/OWNER_RU.md).

## Run locally

Use Node 22.16.0 (see `.nvmrc`). TypeScript and renderer dependencies are pinned in the npm lockfile.

```sh
npm ci
npm run typecheck
npm run lint
npm test
npm run dev
```

Open http://127.0.0.1:4173/ for the illustrated chapter. Merge the two leaves, serve the guest, open the tea shop and repair the window. Open the album in the header to inspect observed items and claim a one-time collection reward; previous garden saves migrate with an explicit partial-history marker. Open /gallery.html for the production atlas and room stages. The original reproducible fixture lives at /fixture.html. Open `/renderer.html?renderer=phaser`, switch the parameter to `pixi` or `dom`, and add `&mode=room` for the room workload. The static server binds loopback.

## Browser verification

```sh
python3 -m pip install playwright==1.57.0 Pillow==12.3.0
python3 -m playwright install chromium
npm run test:e2e
python3 scripts/renderer_benchmark.py --seconds 120 --repetitions 1
```

Use Python 3.11+ for the benchmark. Set `CHROMIUM_PATH` to select a system Chromium explicitly. The E2E suite exercises keyboard, pointer, touch, IndexedDB recovery and concurrent tabs. The benchmark compares the same board actions at four viewport sizes and measures the 200-sprite room for two minutes per renderer. Run on an idle host. A mobile viewport in desktop Chromium provides desktop evidence. Device results and reference recordings have separate gates.

Android Chrome can run the same room workload over a USB connection. The runner serves the build through ADB and exports timing samples from the device. [Android instructions](docs/mobile-renderer.md).

Use `--input-actions 60` with either benchmark to measure the same committed touch moves on each renderer. Artifacts include individual samples, persisted states, screenshot evidence and percentile summaries. Run `python3 tests/renderer_gestures.py` against a build for multi-touch ownership, cancellation and stale gestures.

After building, run `python3 tests/renderer_recovery.py` to exercise WebGL context loss and restoration in the board. To audit a desktop benchmark run, use `python3 scripts/renderer_benchmark.py --verify path/to/receipt.json`. It checks the board and room matrices, required artifacts, and the reported frame times against the raw samples.

For the local development dashboard run `node scripts/control.mjs` and open http://127.0.0.1:4174/. For asset regeneration and revision-independent checks see [asset provenance](docs/art/PROVENANCE.md).

## Documents
- [ТЗ](docs/01_TZ_PRODUCT_RU.md), [architecture](docs/02_ARCHITECTURE.md), [invariants](docs/03_INVARIANTS.md), [UI/UX](docs/04_UI_UX_SPEC.md).
- [Roadmap](docs/05_ROADMAP.md), [acceptance](docs/06_ACCEPTANCE_MATRIX.md), [risks](docs/07_RISKS_AND_UNKNOWNS.md), [tests](docs/08_TEST_STRATEGY.md).
- [Reference](docs/research/REFERENCE.md), [parity](docs/research/PARITY_MATRIX.md), [requirements](docs/requirements.json), [ADRs](docs/adr/), [methodology](docs/METHODOLOGY.md).

The public repository was restored from a complete Git bundle at `8979a121f0a5070e0d94a8fb8c87b2f3b2b5708e`. See the roadmap and ADR-001 for the next gates.

## Revision-bound evidence

`python3 scripts/verify.py` on a clean Git revision runs available checks and writes `evidence/receipt.json` plus hashed logs; use `CHROMIUM_PATH` for an authorized system browser. `EVIDENCE_DIR` can target a separate artifact directory. The receipt is local/unsigned, not a release claim. The separately delivered evidence ZIP contains the receipt for the exact initial commit. `npm run report` validates the registry; if `evidence/receipt.json` exists and matches HEAD, it shows the evidence overlay. Do not copy an old receipt to a new revision and call it current.
