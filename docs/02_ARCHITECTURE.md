# Архитектура и границы

Статус: концепция и исполняемые адаптеры общего spike. Существующий DOM adapter выбран обратимо для P0d; Phaser + React кандидат тяжёлой сцены; production renderer decision PROVISIONAL. Авторитетная модель и SavePort проверены локальными тестами в пределах spike; Результаты браузерных прогонов привязаны к SHA в ADR-001 и отчётах. Мобильное устройство остаётся отдельным gate.

## 1. Context и единица работы

Игрок → локальное приложение → один snapshot состояния и один durable save. Content definitions — неизменяемые данные одной версии. Позже при принятом аккаунте/магазине — HTTPS API модульного монолита и одна PostgreSQL, сервер как владелец платной экономики, клиент как replica. Не вводить очередь, брокер, Redis, отдельную БД на фичу, cron на каждую сущность, отдельный процесс на заказ, пока измеренная потребность не обосновала решение. Веб-публикация не требуется для текущего прототипа.

```mermaid
flowchart LR
  G[Pointer/keyboard input] --> P[Presentation adapter]
  C[Content definitions] --> D[Pure reducer]
  P -->|command + expected revision| S[Session]
  S -->|snapshot + command + clock| D
  D -->|candidate or rejection| S
  S -->|atomic compare-and-set| I[(IndexedDB: one record)]
  I -->|transaction complete| S
  S -->|immutable snapshot + notification| P
  S -->|same snapshot| H[HUD adapter: React candidate]
  P -->|read-only visuals| A[Scene: DOM for P0d]
```

Фактические файлы: `src/core/model.ts` чистый reducer/инварианты; `src/core/save.ts` schema decode; `src/content/fixture.ts` synthetic data; `src/platform/session.ts` единственный владелец опубликованного snapshot; `src/platform/storage.ts` единственный владелец browser storage; `src/presentation/main.ts` DOM, input/clock/render. В production заменить DOM renderer, не переписать domain. Import policy: core → core; content → core/content; platform → core/platform; presentation → public APIs. Core не импортирует DOM, engine, random/clock APIs, storage или network. `npm run lint` — ограниченная статическая fitness-проверка; не полноценный ESLint и не формальное доказательство отсутствия всех побочных эффектов.

## 2. Сравнение альтернатив (ADR-001)

Один сценарий: 4×4 synthetic board, drag одинаковых предметов, отказ для разных, появление чашки, animation, HUD энергии и монет, reload, viewport 360/390/430/768. Далее одинаковый asset pack и нагрузка 2D room: 200 sprites, 20 animated, 10 overlays, 2 минуты на одинаковом мобильном устройстве. Исполняемый сценарий и способ измерения описаны в ADR-001. Таблица ниже фиксирует исходные архитектурные гипотезы.

| Критерий | Phaser + React | PixiJS + React | React/DOM |
|---|---|---|---|
| Code-only production | сцены, input, tweens, assets в коде; официальный TS template | rendering, input, свои lifecycle/scene/tween contracts | JSX/CSS, проще для field/HUD |
| Touch | единый canvas input + DOM boundaries | pointer events + собственный adapter | стандартные Pointer Events, keyboard |
| Изометрия, depth, camera, animation | встроенные сцены, camera, tweens; сильный кандидат | гибкий renderer, больше ответственности за scene/timing | CSS transform/stacking усложняются на насыщенной сцене |
| Core/save/test | одинаковый чистый reducer и SavePort | то же | то же |
| Visual QA | canvas screenshots + accessible DOM | то же | DOM locators удобны, screenshot легко |
| Mobile perf | неизвестно до измерений | неизвестно до измерений; сильный конкурент | неизвестно; risk layout/reflow на большом числе sprites |
| Packaging | Capacitor кандидат; WebGL/WebView context loss проверить | то же | то же |
| Cost/maintenance | меньше самописной игровой инфраструктуры | выгоден если нужен только renderer | минимум runtime для доски, риск роста complexity комнаты |

Документальные источники: https://github.com/phaserjs/template-react-ts (выдача: Phaser 4, React 19.0.0, Vite 6.3.1, TS 5.7.2; не установленные версии); https://docs.phaser.io/phaser/getting-started/project-templates ; https://pixijs.com/8.x/guides/getting-started/ecosystem ; https://github.com/pixijs/pixi-react (Pixi v8, React 19); https://capacitorjs.com/docs/android (требования зависят от major). Проверить engine/peer deps и SDK на конкретных pinned версиях через `npm view ... --json`, установка exact + lockfile + `npm ci`; сравнить 3 адаптера на одном fixture. Не объявлять latest versions на основании старого шаблона. Godot контроль только если WebView/device тесты провалены; Unity исключена пользователем.

Решение: P0d использует существующий DOM Session adapter; Phaser+React+Vite+TS предварительный кандидат тяжёлой сцены (production decision остаётся открытым); Pixi сильнейший конкурент в насыщенном 2D; DOM остаётся игровым entry point и контрольным адаптером. Решение обратимо: reducer и SavePort без engine. Не начать массовое производство ассетов до R01/R02, сравнительного mobile gate и визуального gate владельца; оригинальные образцы текущего P0d разрешены. Условия пересмотра: провал p95 frame time, context restoration, input reliability, production content throughput, заметно более простой Pixi implementation при равной проверяемости. Не оценивать баллы без замеров.

## 3. Модель состояния и команд

`State = schema + contentVersion + revision + board + nextId + energy + coins + orderDone + rng + clock + deadline`. Board: фиксированный массив; null — пустая клетка; blocked индексы определяет versioned definition. Item identity не равен kind. У valid merge два ID расходуются, новый ID возникает; move сохраняет ID. Команды `move`, `generate`, `order`, `tick` требуют expected revision, explicit now. Reducer возвращает success/candidate/effect или rejection/исходный immutable snapshot. Вычисление и валидирование candidate до storage; публикация только после IDB commit. Неудачный commit/неверная команда не публикуют новый snapshot. Reentry пока транзакция в полёте получает BUSY; UI сообщает отказ и не изображает успех. Две вкладки могут читать разные revision, CAS отвергает stale write; пока только reload, production нужен понятный сценарий refresh/merge, без потери локальных изменений. Runtime session listeners не являются вторым владельцем данных. Render loop, animation callbacks никогда не mutate core.

Clock: одно абсолютное deadline, отдельный tick только если изменилось состояние, восстановление при видимости/reload. Domain clamp `max(lastClock, now)` предотвращает начисление из-за отката; большой скачок восстанавливает не выше cap. Подмена часов/редактирование клиента принципиально не защищены для платной экономики. Production: monotonic wall-time anchor для offline, при reconnect авторитетное серверное время, policy отклонений и audit; один scheduler ближайшего deadline (min-heap при доказанном масштабе), без polling на сущность. В прототипе нет background workers. Если потребуется серверная очередь: одна bounded queue / X workers, retry/dead-letter/idempotency, backpressure, справедливость, наблюдаемая latency; отдельный ADR, не строить сейчас.

## 4. Persistence and lifecycle (ADR-002)

IndexedDB transaction с `get`+CAS+`put` внутри одного readwrite transaction; `oncomplete` перед публикацией. Single record, schema/content version проверяются; v0 → v1 только для явно синтетической совместимой формы. Unknown schema/content, invalid bounds/IDs, закрытая клетка, повреждение — fail closed без перезаписи. Офлайн поддержка прогресса не равна offline load: service worker не реализован. Браузер может очистить storage; production нужны export/recovery, резервирование или cloud sync после утверждения, предупреждение о потере, миграционные fixtures каждой поддержанной версии. Требование полной durability при power loss не доказано IDB; проверить target WebView. Сильная альтернатива localStorage — проще, но нет atomic compare-and-set между вкладками; отвергнута. SQLite native возможен лишь при доказанном IDB limit, с миграцией и одним owner. Не хранить одинаковый прогресс в двух независимых системах.

## 5. Контентные контракты (проектная схема, не восстановленная экономика)

| Сущность | Ключевые поля / правила |
|---|---|
| BoardDefinition | id/version, rows/cols, initial slots, lock rule refs, geometry separate from logic |
| ItemDefinition | id, chainId, tier, nextId?, assetId, localized name/description, flags; chain edges acyclic; unique IDs |
| MergeChain | ordered tiers, allowed edges, exceptions typed; no dangling links; max tier has no next |
| GeneratorDefinition | id, level, cost, chargeLimit, cooldown, loot table with positive integer weights, unlock refs; versioned contexts; deterministic selection |
| OrderDefinition / Policy | id, requirements multiset, reward ledger, prerequisites, eligibility, replacement and cancellation rules; stable completion ID |
| EconomyConfig | currency IDs, caps, integer amounts, sources/sinks, recharge policy, server authority policy; no float currency |
| Progression | level thresholds monotonic, unlock graph acyclic or explicit state machine; prerequisite refs; reward IDs |
| RenovationTask | id, roomId, costs, prereq, decor options, reward, objective; atomic completion |
| Scene / Decoration | room id, slot, anchor, depth, hit region, sprite asset variants, placement rules, animation refs |
| Story / Dialogue | chapter/scene/node IDs, localization keys, character IDs, conditions, next refs, checkpoints, replay flags; validate reachable endings; explicit cycles only if bounded |
| EventDefinition | version, event ID, start/end UTC, cohort/eligibility, separate board/economy if required, points/loot/reward milestones, end policy |
| SaveGame | schema, content version, revision, stable instance IDs, economy, progression/story/events, RNG, deadlines, entitlements refs only if server verified |
| AssetDefinition | id, path, source, permission, license, author, dimensions/pivot, atlas, content hash, placeholder flag |

Executed fixture: `src/content/fixture.ts`, board 4×4, 3 original drawn SVG kinds, generator integer weights, one order, cap and interval — synthetic only. Future JSON/data compiler from one source, no duplicated generated files. Validate unique IDs, link integrity, weights/caps, graph reachability, localization keys, asset license and dimensions, event chronology, migration mapping. Pipeline: author asset → provenance and rights review → trim/atlas/export → config → schema/semantic validation → preview with fixture → functional/visual regression → release gate. CLI first, no custom editor unless measured bottleneck warrants it. Original scripts/characters/art/music are own works or licensed; no copied reference materials. `assets/RIGHTS.md` tracks placeholders; later manifest hashes real assets.

## 6. Failure cases & lifecycle

- Drop outside/cancel → no domain command; stale gesture → rejected; keyboard alternative.
- If application is closed after storage commit but before animation: persisted result on load. If close before commit: last committed save; no second reward. Crash durability on physical device still untested.
- Corrupt/unsupported save: no overwrite; show recovery, allow user-approved export/restore later.
- Asset load failure: production explicit retry/placeholder, don't charge energy for visual load failure; core not dependent on visual assets.
- Canvas context loss: rehydrate from snapshot, discard pending animation, no replay of rewards. Test app background/resume, orientation, safe areas, WebView context loss.
- Online future: auth device linking/restore and sync, server command idempotency ledger, server transaction across currency/reward/entitlement, conflict policy by save version, never client-signed currency authority. GDPR/consent/data minimization and platform rules reviewed at decision time.

## 7. Quality attributes

See NFR IDs in `01_TZ_PRODUCT_RU.md`. Budgets preliminary and unmeasured; test environment explicit. Optimize after profile: initial board reducer O(cells), acceptable while small; large state/room use diff snapshots, selector subscriptions, texture atlases, pooling where measured. Avoid full redraw per frame; current DOM redraw only on state changes, temporary. Content-authoring throughput measured as one new chain + 1 room variant from config with no reducer edits; verify in P2.
