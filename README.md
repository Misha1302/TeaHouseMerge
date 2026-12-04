# TeaHouseMerge / «Чайный сад»

Independent code-first 2D game project, targeted behavioral equivalence to Merge Teahouse using original content. This iteration is an architectural foundation, not a finished game, not a clone of its original art, not commercially released. No Unity. Production candidate Phaser + React + Vite; executable fallback TypeScript + DOM due to inaccessible npm registry. No server needed for the game; local dev HTTP only.

## Run (fallback)

Observed Linux, Node 22.16.0, npm 10.9.2, global TypeScript 5.8.3. Python 3 + Playwright 1.57.0 optional for browser tests. `npm ci` has zero external JS dependencies; compiler is an explicit separately pinned tool, not in lockfile; no claim that npm-only install is self-contained. On an authorized internet-connected machine:

```sh
nvm use 22.16.0 # or install exact Node separately
npm install -g typescript@5.8.3
npm ci
npm run lint
npm run typecheck
npm run test
npm run build
npm run dev
```

Open http://127.0.0.1:4173/ in an authorized browser. Drag leaf to other leaf, generate, complete order. Test parameters are synthetic. Reload should preserve progress using IndexedDB; browser E2E not yet verified. No full offline app shell. Local dev server binds loopback and is not production-ready.

Browser QA:

```sh
python3 -m pip install playwright==1.57.0
python3 -m playwright install chromium
npm run test:e2e
# or CHROMIUM_PATH=/path/to/authorized/chromium npm run test:e2e
```

Do not change administrator browser policy. The sandbox browser rejected localhost with `ERR_BLOCKED_BY_ADMINISTRATOR`; move to an authorized environment. Inspect `evidence/*.png` after successful run. CI file defined but no remote CI run. `npm run lint` is architecture fitness guard, not a substitute for full lint; `npm run check:content` and `npm run report` separate.

## Documents
- [ТЗ](docs/01_TZ_PRODUCT_RU.md), [architecture](docs/02_ARCHITECTURE.md), [invariants](docs/03_INVARIANTS.md), [UI/UX](docs/04_UI_UX_SPEC.md).
- [Roadmap](docs/05_ROADMAP.md), [acceptance](docs/06_ACCEPTANCE_MATRIX.md), [risks](docs/07_RISKS_AND_UNKNOWNS.md), [tests](docs/08_TEST_STRATEGY.md).
- [Reference](docs/research/REFERENCE.md), [parity](docs/research/PARITY_MATRIX.md), [requirements](docs/requirements.json), [ADRs](docs/adr/), [methodology](docs/METHODOLOGY.md).

Continue P0 in authorized browser/network, then capture reference; see roadmap. Repository local only, branch `main`; no remote authorized. A Git bundle is provided separately (clone with `git clone TeaHouseMerge.bundle TeaHouseMerge`); source ZIP contains tracked source only. For publication later, explicitly choose private namespace/remote, inspect status, `git remote add origin <approved-url>`, `git push -u origin main`, verify actual remote SHA. No force push.

## Revision-bound evidence

`python3 scripts/verify.py` on a clean Git revision runs available checks and writes `evidence/receipt.json` plus hashed logs; use `CHROMIUM_PATH` for an authorized system browser. `EVIDENCE_DIR` can target a separate artifact directory. The receipt is local/unsigned, not a release claim. The separately delivered evidence ZIP contains the receipt for the exact initial commit. `npm run report` validates the registry; if `evidence/receipt.json` exists and matches HEAD, it shows the evidence overlay. Do not copy an old receipt to a new revision and call it current.
