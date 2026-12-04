# План работ — full product, не MVP

Реестр требований и задач `requirements.json` — источник связей, владельцев, зависимостей, проверок и статусов. Порядок ниже не отменяет ни одного подтверждённого требования; неизвестные механики закрываются исследованием либо документированным решением владельца. Технический P0 не является готовым пользовательским MVP.

| Этап | Зависимости и результат | Gate |
|---|---|---|
| P0a foundation | identity, reference map, docs, deterministic reducer, SavePort, CI, minimal fixture | A1–A8; текущий PARTIAL: registry/browser blockers |
| P0b reference capture | R01/R02/R03/R05/R08 параллельно при доступе к игре, версия/регион; R04 real timers | evidence: full initial state transition set, first progression slice; no invented economy |
| P0c renderer decision | восстановить npm registry, pin versions, сравнить Phaser/Pixi/React/DOM одинаковым сценарием и device workload | ADR-001 accepted only after measurements; browser E2E, real device, no visual regression |
| P1 core cycle | board states, all confirmed generator/item/merge rules, orders, energy/currency, save migration/recovery, onboarding, accessible controls | deterministic contract tests + actual E2E; replay/negative; verified early cycle |
| P2 quality + content pipeline | original art sample chains/room, asset rights, localization, atlases, scene adapter, animation/interaction budget, content CLI | owner approved look & feel; data-only content addition, profile on target devices |
| P3 progression and teahouse | complete discovered chains, inventory/collections, XP/unlocks, renovation, decoration variants, story/checkpoints; discovery of late game | R06/R07 catalog, complete configured graph, room and chapter flow, economy measured |
| P4 events/full coverage | event lifecycle/templates, rewards/collections, temporary board, optional relationship/competitions if confirmed, daily tasks | per-event parity; close scope snapshot; user approves differences; no unsupported gimmicks |
| P5 packaging & operation | Capacitor Android/iOS verified build, offline, storage recovery, device perf, privacy/accessibility, localization, monitoring if server justified | device matrix, crash/resume, performance budgets, release checklist |
| P6 commercial optional | separately authorized backend/auth/sync/payments/ads; server authority, one DB | threat model, sandbox tests, platform compliance, independent release contract and owner signoff |

Parallelism: research and pure core independent when fixtures remain explicitly synthetic; art pipeline can prototype while R03 runs but no mass production until engine and style sample accepted; UX renderer adapter and core contract independent only if contract frozen; P6 never blocks independent core. Critical path P0b/P0c → P1 → P2/P3 → P4 → P5. Content volume driven by discovered chains, rooms, dialogue nodes, event templates and original art; no calendar estimate until catalog/throughput measured. Track counts separately, not percentage without denominator.

## Next dependency-safe action for Codex

1. Read `AGENTS.md`, `README.md`, `docs/01_TZ_PRODUCT_RU.md`, ADRs, `docs/07_RISKS_AND_UNKNOWNS.md`, `docs/research/REFERENCE.md`. Verify git status/HEAD. Do not alter acceptance to green.
2. In an authorized environment run the full `npm run test:e2e` using Chromium; open actual screenshots and fix issues, repeat. Then pin/install Phaser+React+Vite and Pixi+React in a disposable comparison branch or harness; run the same domain/SavePort test and mobile workload. No engine-specific domain types.
3. Obtain lawful reference recordings/installed game, R01/R02 and expand observation catalog with frame locators. R03/R05 for first chains/orders. Do not claim parity until evidence. Keep separate commits; update evidence and register after each tested SHA.
4. Continue first unmet P1 requirement only after P0 evidence gates. User authorization required for remote namespace, publication, paid services and commercial operations.
