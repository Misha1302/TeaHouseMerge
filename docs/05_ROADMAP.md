# План работ — full product, не MVP

Реестр требований и задач `requirements.json` — источник связей, владельцев, зависимостей, проверок и статусов. Порядок ниже не отменяет ни одного подтверждённого требования; неизвестные механики закрываются исследованием либо документированным решением владельца. Технический P0 не является готовым пользовательским MVP.

| Этап | Зависимости и результат | Gate |
|---|---|---|
| P0a foundation | identity, reference map, docs, deterministic reducer, SavePort, CI, minimal fixture | A1–A8; текущий PARTIAL: см. SHA и результаты в ADR-001; устройства и референс остаются открыты |
| P0b reference capture | R01/R02/R03/R05/R08 параллельно при доступе к игре, версия/регион; R04 real timers | evidence: full initial state transition set, first progression slice; no invented economy |
| P0c renderer decision | сравнить зафиксированные версии Phaser/Pixi/React/DOM одинаковым сценарием и device workload | ADR-001: DOM для визуального среза; Phaser + React кандидат тяжёлой сцены; окончательный production gate после физических устройств и профилирования |
| **P0d visual slice (приоритет владельца)** | [Art Bible](09_ART_BIBLE.md), оригинальные иллюстрации и интерактивные экраны поля/чайной; текущий core fixture, независимая оценка | T-VISUAL-SLICE и T-VISUAL-GATE: фактический UI, обязательная визуальная рубрика, отсутствие блокирующих дефектов, явное принятие владельцем; NOT_RUN до свидетельств |
| P1 core cycle | board states, all confirmed generator/item/merge rules, orders, energy/currency, save migration/recovery, onboarding, accessible controls | deterministic contract tests + actual E2E; replay/negative; verified early cycle |
| P2 quality + content pipeline | original art sample chains/room, asset rights, localization, atlases, scene adapter, animation/interaction budget, content CLI | owner approved look & feel; data-only content addition, profile on target devices |
| P3 progression and teahouse | complete discovered chains, inventory/collections, XP/unlocks, renovation, decoration variants, story/checkpoints; discovery of late game | R06/R07 catalog, complete configured graph, room and chapter flow, economy measured |
| P4 events/full coverage | event lifecycle/templates, rewards/collections, temporary board, optional relationship/competitions if confirmed, daily tasks | per-event parity; close scope snapshot; user approves differences; no unsupported gimmicks |
| P5 packaging & operation | Capacitor Android/iOS verified build, offline, storage recovery, device perf, privacy/accessibility, localization, monitoring if server justified | device matrix, crash/resume, performance budgets, release checklist |
| P6 commercial optional | separately authorized backend/auth/sync/payments/ads; server authority, one DB | threat model, sandbox tests, platform compliance, independent release contract and owner signoff |

Parallelism: research and pure core independent when fixtures remain explicitly synthetic; art pipeline can prototype while R03 runs but no mass production until engine and style sample accepted; UX renderer adapter and core contract independent only if contract frozen; P6 never blocks independent core. До решения владельца о художественном направлении сохраняется запрет на тиражирование ассетов. Независимые механики, миграции, исследования и исправления продолжаются параллельно. Разрешена реализация текущего среза на обратимом выборе renderer без ожидания недоступных телефонов; физический gate, R01–R08 и прочие зависимости не отменены. Critical path P0b/P0c/P0d → P1 → P2/P3 → P4 → P5. Content volume driven by discovered chains, rooms, dialogue nodes, event templates and original art; no calendar estimate until catalog/throughput measured. Track counts separately, not percentage without denominator.

## Next dependency-safe action for Codex

1. Read `AGENTS.md`, `README.md`, `docs/01_TZ_PRODUCT_RU.md`, ADRs, `docs/07_RISKS_AND_UNKNOWNS.md`, `docs/research/REFERENCE.md`. Verify git status/HEAD. Do not alter acceptance to green.
2. Выполнить текущий P0d: Art Bible → реальные оригинальные assets → интерактивный срез → UI-проверки и независимая визуальная оценка → явное решение владельца. Параллельно, при доступе к физическим устройствам: reproduce the full `npm run test:e2e` using Chromium; open actual screenshots and fix issues, repeat. Run the checked-in comparison harness on the same physical mobile device for each renderer; retain WebView, device and thermal conditions. No engine-specific domain types.
3. Obtain lawful reference recordings/installed game, R01/R02 and expand observation catalog with frame locators. R03/R05 for first chains/orders. Do not claim parity until evidence. Keep separate commits; update evidence and register after each tested SHA.
4. Continue first unmet P1 requirement only after P0 evidence gates. User authorization required for remote namespace, publication, paid services and commercial operations.

## Состояние после художественной переработки

На `89d87c8` цикл первой авторской главы дошёл до шести заказов и трёх ремонтов, а независимое ревью обнаружило две воспроизводимые ошибки. На `5fbab81` повторное ревью проверило их исправления на touch и при 150% текста. На `3af07c9` добавлены постоянный альбом, миграции и однократные награды. Цели физического профилирования P0c и исследования установленной оригинальной игры P0b открыты. Независимое ревью и запись полного сценария не заменяют решение владельца об образце для будущего каталога.

На `cee6249` добавлен отдельный настраиваемый слот декора с тремя вариантами, сохранением и привязкой к двум состояниям комнаты. Перед тиражированием художественного каталога остаётся решение владельца по [работающему образцу](visual-audit/review-cee6249/OWNER_RU.md). Независимые следующие задачи включают опыт и уровни, восстановление после системных прерываний и наблюдения оригинала.

## Новые клиенты (ответ на отзыв игрока)

По обратной связи PF-02 (`docs/PLAYER_FEEDBACK.md`) глава расширена до девяти заказов и пяти гостей: к Мэй, Хан и Линь добавлены травница Юнь (деревня за рекой) и лодочник Бо (пристань). Юнь возвращается третьим заказом с продолжением прошлой просьбы. Гость, речь и ответ — данные заказа, версия контента `garden-4`; сохранение шести заказов открывает новых клиентов без пересчёта наград и прогресса. Игровая часть пройдена реальной игрой (`tests/guest_e2e.py`), растровые портреты Юнь и Бо остаются открытыми (VIS-11).

## Состояние после FR-15 (garden-5)

Контент `garden-5` добавляет `progression`: пороги уровней 0/30/150/400, XP заказа (= его монетная награда) и XP ремонта 20/40/60, а также три открытия — `recipe-hint`, `album-hints`, `guest-preview`. XP нигде не хранится: `experience`/`standing` в `src/core/model.ts` выводят его из `progress.orders`/`progress.repairs`, поэтому STALE, провал записи и повторный `decode` не могут начислить его второй раз. Unlocks в этом срезе — только пояснения, ни один обязательный глагол не проверяет уровень, поэтому миграция garden-1…garden-4 открывается в любом состоянии и глава проходима (I16/I17 в `docs/03_INVARIANTS.md`). Числа — авторское решение, паритет с Merge Teahouse (R02/R05/R06) не заявляется: пороги и награды не подтверждены референсом. Ожидание и фактические проверки — `docs/workstreams/FR-15-progression.md`; unit `tests/progression.test.mjs`, реальная игра `tests/progression_e2e.py` в `npm run test:e2e`. Открыто: гейтящие unlocks (generators/rooms/mechanics), подтверждённые пороги и production-темп.
