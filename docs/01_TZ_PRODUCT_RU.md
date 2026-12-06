# Техническое задание — TeaHouseMerge (кандидат v0.1)

## Цель и приёмка
Независимая полноценная 2D-игра для мобильного casual-аудитории: игрок короткими сессиями объединяет предметы, обслуживает гостей, восстанавливает чайную, развивает коллекции и открывает сюжет/события. «1 в 1» = целевая эквивалентность наблюдаемых сценариев, темпа, геометрии, правил и обратной связи в согласованной версии; не копирование кода, бренда, персонажей, изображений, музыки или текста. Исходная игра определена в [исследовании](research/REFERENCE.md). No Unity; всю реализацию и контент Codex должен менять текстом, без обязательных визуальных редакторов. Цель не типовая Merge-2/MVP. Коммерческая часть условна до отдельного решения. Никаких реальных платежей, публикации или backend в spike.

Целевая аудитория (гипотеза): взрослые и подростки, предпочитающие расслабленный merge, интерьерную кастомизацию и сюжет; валидировать через UX-сессии. Платформы: портретный Android/iOS, веб для dev, планшетная адаптация. Поддерживаемые OS/устройства утверждаются после Capacitor/mobile gate. Языки RU/EN для начала, остальные после scope approval; всё локализуемо. Не считать текущий UI принятым. Архитектурный spike — инструмент проверки, не реализация всего ТЗ.

## Игровой цикл и сценарии
Основной: загрузка/resume → поле и заказ → выбрать/сгенерировать ингредиенты → merge → выполнить заказ (атомарный расход/награда) → выполнить доступную задачу ремонта → выбрать декор → сюжет/следующая цель → возврат на поле. Дополнительный: из меню события выполнить заказ и event action, получить reward, вернуться без повреждения main state. Альтернативный: неподходящая пара, пустая/закрытая клетка, полный board/склад, низкая энергия — объяснить причину и доступное действие, без скрытых расходов. Прерывание: cancel gesture, уход в фон, network loss, storage failure, crash, reload → last committed state, восстановление времени и явный recovery. При включённых коммерческих сценариях sandbox purchase/restore/pending/error, без клиентской авторитетной экономики. Экранные контракты см. [UI/UX](04_UI_UX_SPEC.md). Данные и ownership см. [архитектуру](02_ARCHITECTURE.md) и [инварианты](03_INVARIANTS.md).

## Функциональные требования
Все требования — кандидат полного продукта; UNKNOWN означает, что точные параметры или наличие отдельных подмеханик требуют R01–R08 или решения владельца. PROPOSED — самостоятельный контракт, не claim об оригинале. Стабильный источник реестра `requirements.json`; этот документ — читабельное представление той же версии. Product PLANNED не равен состоянию synthetic spike. Priority обозначает порядок разработки, не допустимость пропуска. Зависимости здесь — контракты/интерфейсы; этапы в roadmap. Общий failure contract: неуспешная mutation сохраняет последнюю подтверждённую модель, ясное feedback/recovery. Все сценарии traceable в registry.

### FR-01 — Запуск и возобновление

**P1 · platform · O08/PROPOSED**. Зависимости: FR-24.

При открытии приложение валидирует контент и сохранение, восстанавливает последнее подтверждённое состояние и актуальные дедлайны. При первом запуске создаёт профиль только если записи действительно нет. Ошибка загрузки или неизвестная версия не сбрасывает прогресс.

Критерий: Given валидное сохранение и пропущенный дедлайн, when reload/resume, then тот же board/order/balance с разрешённым восстановлением; при ошибке показывается recovery без overwrite.

### FR-02 — Обучение первому циклу

**P1 · UX · O01/INFERRED**. Зависимости: FR-01, FR-03, FR-04, FR-09, FR-10.

Новый игрок получает контекстные подсказки для merge → заказа → ремонта; завершённый шаг фиксируется, прерывание возобновляет нужный шаг. Не блокировать уже понятное действие лишней модальностью. Ремонт на раннем вертикальном срезе использует контракт FR-17, полная room graph позже.

Критерий: Given новый профиль, when выполнить первый цикл с одним перерывом, then игрок видит только актуальную подсказку и получает каждую награду один раз.

### FR-03 — Поле и состояние клеток

**P1 · core · O02/O11/SOURCE_BASED+UNKNOWN**. Зависимости: FR-24.

Доска определена контентом (размер, типы клеток, initial items). Отображает занятые, пустые, ограниченные клетки и доступность; размер оригинала после R02. На границах и полном поле не теряет предметы.

Критерий: Given фиксированная конфигурация, when загрузить, then все клетки/предметы совпадают с projection; locked/overflow не меняют баланс или IDs.

### FR-04 — Объединение предметов

**P1 · core · O01/O11/SOURCE_BASED+UNKNOWN**. Зависимости: FR-03.

Совместимые предметы переходят по разрешённому ребру chain; две исходные сущности расходуются, новый предмет занимает целевую клетку; несовместимые/max tier/отмена сохраняют исходное состояние. Правила special merges уточняются R02.

Критерий: Given два одинаковых не-max и другая пара, when drop, then valid создаёт один next, invalid ничего не меняет; replay одной revision не дублирует.

### FR-05 — Перенос, отмена и lock/unlock

**P1 · core · O09/O11/UNKNOWN**. Зависимости: FR-03, FR-04.

Перенос в свободную доступную клетку сохраняет identity, drag outside/cancel не меняет модель. Swap, undo и разблокировка только после подтверждения/утверждения rules. Нет ручной синхронизации.

Критерий: Given occupied/empty/locked/max and stale gesture, when move/cancel, then соблюдается таблица переходов R02, нет потерянных items.

### FR-06 — Генераторы и RNG

**P1 · economy · O11/UNKNOWN**. Зависимости: FR-03.

По действию на доступный генератор создаётся предмет из versioned loot table, списывается цена и заряд атомарно; полный board, недостаток энергии или cooldown — отказ. Условия открытия, веса, multipliers по R03/R04.

Критерий: Given charge and free cell, when generate, then ровно один валидный item, точные расходы; при full/zero/cooldown состояние unchanged; replay по seed/clock равен.

### FR-07 — Цепочки и special items

**P3 · content · O09/O11/UNKNOWN**. Зависимости: FR-04, FR-06.

Весь обнаруженный каталог levels, generators, special items, lock/ice/bubble mechanics; уникальные id, tier, assets и merge graph. Не вводить неподтверждённую механику как факт.

Критерий: Given полный утверждённый каталог, when валидировать и пройти каждое ребро, then нет циклов, dangling refs и невозможных переходов; special cases R06 покрыты.

### FR-08 — Инвентарь, удаление и переполнение

**P3 · core · O09/O11/UNKNOWN**. Зависимости: FR-03, FR-07.

Перемещение board↔storage сохраняет instance ID; ёмкости и стоимость расширения параметризованы. Продажа/удаление/undo согласно исследованной политике, необратимое действие ясно. При full/ошибке нет потери.

Критерий: Given полный склад/поле, when transfer/sell/cancel, then атомарно изменяются только разрешённые записи, ID не дублируется и расход/награда один раз.

### FR-09 — Заказы: представление и eligibility

**P1 · core · O01/O02/SOURCE_BASED**. Зависимости: FR-03, FR-04.

Лента заказов показывает гостя, multiset требований, награду и готовность. Набор и выбор по level/story policy из R05; недоступный заказ не выглядит готовым.

Критерий: Given разные количества требуемых предметов, when board меняется, then готовность соответствует multiset, без учёта одного item дважды.

### FR-10 — Выдача заказа

**P1 · core · O01/SOURCE_BASED**. Зависимости: FR-09.

Команда completion проверяет eligibility и расходуемые IDs, атомарно потребляет их и начисляет награду; animation после commit, повтор по order ID/revision не повторяет. При ошибке save не расходует предметы.

Критерий: Given ready/not ready и stale повтор, when complete, then exact item/coin/XP delta один раз или unchanged; после reload заказ завершён.

### FR-11 — Обновление и выбор заказов

**P1 · economy · O11/UNKNOWN**. Зависимости: FR-09, FR-10.

Из versioned policy создаются последующие заказы по prerequisites и контексту; отмена, смена, таймер только по evidence/решению. Не создавать невозможные обязательные заказы или незакрываемые блокировки без policy.

Критерий: Given этап прогрессии и набор завершений, when refresh/order completion, then допустимые новые требования, без duplicated IDs; R05 воспроизводим.

### FR-12 — Энергия, заряд и дедлайны

**P1 · economy · O02/O09/OBSERVED+UNKNOWN**. Зависимости: FR-06.

Отображение баланса и причины расхода; recovery через deadlines, cap/charges/cooldown, explicit clock. Большие скачки и rollback обрабатываются по policy; платный баланс не доверяется клиенту.

Критерий: Given exact boundary, foreground/background/rollback, when time advances or command, then не превышен cap, начислено ровно разрешённое, ноль расходов при failure.

### FR-13 — Валюты и баланс

**P1 · economy · O02/O01/OBSERVED+SOURCE_BASED**. Зависимости: FR-10, FR-12.

Целочисленные валюты и ledger sources/sinks; связать заказы с ремонтом и progression. Premium currency, цены, multiplier, daily reward только после R03/R05/R06 и решения. Отказ при недостатке без частичного расхода.

Критерий: Given источник/расход и insufficient balance, when transact, then exact delta, неотрицательный баланс, атомарность, replay не удваивает.

### FR-14 — Коллекции и discovery

**P3 · content · O05/O07/SOURCE_BASED**. Зависимости: FR-07, FR-10.

Каталог открытых tiers/sets, отображение прогресса; награда за критерий открытия фиксируется по уникальному milestone, не повторяется после reload; состояние скрытых предметов не раскрывает лишнего.

Критерий: Given неоткрытый tier и повторное discovery, when merge/claim, then прогресс и награда обновляются один раз по policy.

### FR-15 — Уровни, XP и unlocks

**P3 · progression · O01/O02/SOURCE_BASED**. Зависимости: FR-10, FR-13.

Versioned graph уровня/репутации, XP thresholds и prerequisites; открыть соответствующие generators, rooms, orders, mechanics. Не выдумывать точные пороги; blocked prerequisite виден игроку.

Критерий: Given level threshold−1/at/above, when reward, then доступ изменяется согласно графу и rewards once; no dead-end.

### FR-16 — Темп прогрессии и цели

**P3 · economy · O09/O12/UNKNOWN**. Зависимости: FR-11, FR-12, FR-15.

Прогрессия связывает циклы с понятными ближайшими целями. Сравнить time/orders/energy per milestone по cohort; не вводить artificial waits или платный барьер без approved policy.

Критерий: Given approved reference sample, when симулировать и играть фиксированные milestones, then метрики попадают в заранее утверждённые интервалы; расхождения записаны.

### FR-17 — Восстановление чайной

**P3 · room · O03/O01/SOURCE_BASED**. Зависимости: FR-10, FR-13, FR-15.

Room graph и задачи ремонта, prerequisites, стоимость, награда. Выбор доступной задачи, атомарная оплата и смена scene state; выход/прерывание не дублируют ремонт.

Критерий: Given eligible task and enough coins, when commit, then один completed task/изменённая комната/точный расход, reload сохраняет; insufficient no change.

### FR-18 — Декорации и камера

**P3 · room · O03/O06/SOURCE_BASED+OBSERVED**. Зависимости: FR-17.

Сцена с изометрической композицией, depth sorting, slots и variants; три варианта мебели там, где подтверждено; preview и сохранение выбора, camera/long press по R07. Нет потери ранее earned decor.

Критерий: Given unlocked slot with variants, when choose/confirm/change and reload, then совпадают variant/placement и cost policy; invalid overlap rejected.

### FR-19 — Сюжетные главы и диалоги

**P3 · story · O04/SOURCE_BASED**. Зависимости: FR-15, FR-17.

Собственный сюжет исторической чайной и второй возможности, оригинальные имена/тексты/сцены; версионируемые nodes, unlocks, checkpoints; темп выхода глав — продуктовый план, не гарантия расписания оригинала.

Критерий: Given eligible chapter and mid-dialog interruption, when advance/return, then правильный checkpoint и next node; unreachable branches выявляются validation.

### FR-20 — Персонажи, отношения и выбор

**P3 · story · O04/O09/INFERRED**. Зависимости: FR-19.

Оригинальные персонажи с согласованным визуалом. Choice/relationship affinity только если подтверждено или принято владельцем; choice consequences прозрачны, повторное открытие не удваивает reward.

Критерий: Given two permitted choices, when choose/reload, then branch/relationship state conforms approved graph; отсутствуют невалидные переходы.

### FR-21 — События: отдельное поле

**P4 · events · O05/SOURCE_BASED**. Зависимости: FR-04, FR-10, FR-14, FR-15.

Event definition: eligibility, start/end, отдельные pieces/board, reward milestones. Заказ даёт event piece по policy, merge и random bonus только в event context; переход назад сохраняет main board.

Критерий: Given active Kite-like event, when order→event merge→return, then event reward once, основной board unchanged except explicit transfer; expired event denies new claims per policy.

### FR-22 — События: очки, обмен, карты

**P4 · events · O06/O07/SOURCE_BASED**. Зависимости: FR-14, FR-18, FR-21.

Event points → декорации, фазы, карточные наборы и milestones; permanent earned decor сохраняется после окончания. Для River Town-like template 9 фаз как reference example, не универсальная константа.

Критерий: Given threshold and deadline, when redeem/claim twice/restart, then one reward, balance correct, permanent decor retained, unavailable exchange rejected.

### FR-23 — События: календарь и ежедневные/соревновательные механики

**P4 · events · O07/O09/UNKNOWN**. Зависимости: FR-21, FR-22.

Версионированный календарь, time zone and event end policy; daily tasks/competition only after confirmation and authorization. Чёткий remaining time и переход после завершения.

Критерий: Given boundary before/at/after deadline, when resume/claim, then deterministic lifecycle; no event leakage or duplicate reward, calendar matches approved schedule.

### FR-24 — Сохранение, reload, восстановление

**P1 · platform · O08/PROPOSED**. Зависимости: нет.

Одна durable запись по schema/content version и revision; CAS между вкладками; migration, corruption fail closed; restore/export/recovery для production; нет молчаливого reset. Foundation до FR-01; тестовые модели остальных функций интегрируются без циклической зависимости.

Критерий: Given existing save, stale writer, corruption or quota, when write/reload, then committed state preserved, rejected changes not published, explicit recovery.

### FR-25 — Офлайн и прерывания

**P5 · platform · O08/UNKNOWN+PROPOSED**. Зависимости: FR-24.

Для локального продукта играть без сети после установки ресурсов; suspension/reload/OS kill восстанавливают последний committed state; network-only функции сообщают ограничение. Не обещать offline shell до реализации.

Критерий: Given offline after install and background/kill, when open and act, then board/reward preserved; network-required action fails without loss, no double claim.

### FR-26 — Настройки, звук, доступность

**P2 · UX · O10/PROPOSED**. Зависимости: FR-01.

Язык, звук/музыка, reduced motion и при необходимости haptics, безопасный back; доступные controls/labels, понятная ошибка. Хранить preferences отдельно от progress, без technical toggles.

Критерий: Given long labels, muted/reduced motion and keyboard, when operate/resume, then feedback remains understandable, settings preserved, no clipped text.

### FR-27 — Поддержка и приватность

**P5 · platform · O08/PROPOSED**. Зависимости: FR-24.

Понятный help/recovery путь, data minimization, consent и privacy policy для фактических данных; export/delete where applicable, no sensitive telemetry, diagnostics opt-in.

Критерий: Given отказ consent/запрос удаления/ошибка, when use, then policy honored and gameplay accessible where possible, no secret logs; review against release jurisdiction.

### FR-28 — Аккаунт и синхронизация (условно)

**P6 · server · O08/UNKNOWN**. Зависимости: FR-24, FR-27.

Только после authorization. Device linking, auth/session/recovery and cloud sync; server authoritative economy, version conflict policy, no client balance trust. Не создавать backend для текущего офлайна.

Критерий: Given two devices/revoked session/conflict, when sync, then deterministic conflict policy, no loss/replay, authenticated authorized mutations; threat model.

### FR-29 — Магазин и покупки (условно)

**P6 · server · O08/SOURCE_BASED**. Зависимости: FR-13, FR-28.

Только после решения владельца, price disclosure and platform purchase sandbox; server verified receipts, idempotent entitlements, pending/cancel/refund/restore; не приобретать реальные товары в spike.

Критерий: Given sandbox duplicate/pending/refund receipt, when validate, then entitled once or revoke according policy, no client-only credit, clear outcome.

### FR-30 — Реклама и награды (условно)

**P6 · server · O08/SOURCE_BASED**. Зависимости: FR-13, FR-27, FR-28.

Rewarded ads/other ads only if approved; consent, availability, frequency, no deceptive triggers, reward only on verified completion according risk; failure/cancel not charged.

Критерий: Given no fill/cancel/duplicate completion, when attempt, then reward once only if eligible, no mandatory ad to recover loss, privacy observed.

### FR-31 — Локализация и контентные версии

**P2 · content · O12/SOURCE_BASED**. Зависимости: нет.

RU/EN initial, eventual other supported reference languages after decision. String keys, pluralization, gender/context, fonts, fallback and migration; no copied dialogue. Content version pinned to save and migration graph. Схемы и language pipeline готовы раньше полной сюжетной реализации.

Критерий: Given all locale keys and long RU strings, when switch and reload, then no missing keys/clipping, narrative grammar reviewed, progress unchanged.

### FR-32 — Арт, анимация и аудио

**P2 · art · O10/OBSERVED+SOURCE_BASED**. Зависимости: FR-03, FR-04.

Original coherent style, sprite atlases, independent visual-only motion, sound cues, room/character assets and rights. Quality sample approved before scale; placeholder never accepted as final.

Критерий: Given fixed game scene, when merge/drag/cancel/change room/reduced motion, then animation feedback within approved budgets, same domain deltas, art rights complete.

### FR-33 — Инструменты контентного производства

**P2 · content · PROPOSED**. Зависимости: FR-03, FR-04.

Single versioned source; CLI validates schemas/graph/assets/rights and builds derived atlas/catalog; preview and test chain, no forced manual scene editor. Optional editor only measured. Полный каталог FR-07 создаётся после этого pipeline.

Критерий: Given new chain and room variant, when add via config+assets, then validation/preview/build/tests succeed with no reducer edits; generated files not hand edited.

### FR-34 — Мобильная упаковка

**P5 · platform · PROPOSED**. Зависимости: FR-24, FR-25, FR-32.

Capacitor candidate after renderer/device evidence; build Android/iOS with safe areas, orientation, lifecycle, audio/haptics, storage migration. No signing/deploy without authority.

Критерий: Given agreed Android/iOS device matrix, when install/launch/background/reload, then core flows work, performance budgets and storage tests pass.

### FR-35 — Гостевые заказы: новые клиенты и продолжение

**P3 · story · O04/PROPOSED (обратная связь PF-02)**. Зависимости: FR-09, FR-19.

Новым клиентам нужны собственные задания, а не переименованные прежние. Каждый гость — данные контента: собственный портрет, причина прихода, манера речи и ответ после выдачи заказа. Порядок клиентов детерминирован и не зависит от анимации, FPS или открытых экранов; заказ выполним в момент выдачи; хотя бы один гость возвращается с продолжением прошлой просьбы. Портрет — объявленная ссылка контента, без особых случаев в CSS и presentation. Отказ без предметов, однократная выплата и перезапуск с активным заказом сохраняются; прежние награды и прогресс не пересчитываются.

Критерий: Given завершённая прежняя глава или новый старт, when играть от появления гостя до выдачи заказа, then гость с собственным портретом и речью выдаёт выполнимый заказ, награда ровно одна, продолжение прошлой просьбы доступно, а ранее заработанные награды и прогресс сохранены.

## Нефункциональные требования

Бюджеты предварительные до согласования устройств и референса. Ни один performance/UX budget ещё не измерен на физическом устройстве. У каждого указаны условия и метод.

### NFR-01 — Единый владелец состояния

**P0 · engineering**. Все mutation через typed command/reducer, publish after save; 0 external core imports/second store; no per-entity polling.

Проверка: fitness + review + replay; inspect architecture each change.

### NFR-02 — Детерминизм и атомарность

**P0 · engineering**. 100% specified deterministic transitions on fixed seed/clock; rejection unchanged; transaction invariants I01–I12.

Проверка: unit/property/differential and storage E2E.

### NFR-03 — Производительность кадра

**P2 · QA**. Provisional p95 ≤16.7 ms at 60Hz target mid device, ≤33.3ms weaker tier; 2-min board+room stress 200 sprites/20 animations; define device before gate.

Проверка: native profiling p95 and dropped frames, fixed build/scene.

### NFR-04 — Отзывчивость ввода

**P2 · QA**. p95 pointer-to-visible-feedback ≤100ms on agreed device, 50 interactions per state; merge durations per UX spec.

Проверка: high-speed capture/performance markers, touch/mouse.

### NFR-05 — Запуск и память

**P5 · QA**. Provisional cold start ≤3s warm installed assets on mid device, p95 of 20 starts; PSS/RSS ≤300 MiB in typical 15min session, no monotonic growth >10% after warmup.

Проверка: actual Android/iOS traces, offline and resource-load cases; revise budgets with owner.

### NFR-06 — Адаптация экрана и доступность

**P2 · UX**. 360×800,390×844,430×932,768×1024,320×740; no horizontal overflow/clipping; controls ≥44 CSS px except approved board constraints; contrast and focus, 150% text.

Проверка: Playwright geometry/screenshots + real device, keyboard/accessibility audit.

### NFR-07 — Сохранность данных

**P1 · platform**. 0 silent reset or duplicate commits in specified fault suite; 100% supported migrations, corruption fail closed; physical kill/eviction and recovery verified separately.

Проверка: IDB E2E multi-tab/quota/crash, device tests; save schema fixtures.

### NFR-08 — Безопасность и приватность

**P5 · security**. 0 unresolved critical/high findings in approved release threat model; no secrets/PII in logs; server-authoritative commercial transactions; permission/consent.

Проверка: secret/dependency scan, security review, sandbox replay, data-flow audit.

### NFR-09 — Воспроизводимость разработки

**P0 · engineering**. Pinned node/compiler/dependency lock, clean clone build/test, CI same commands; textual implementation; no Unity/mandatory editor.

Проверка: npm ci, tsc, build, tests, CI logs; compare installed versions.

### NFR-10 — Качество контента и права

**P2 · art**. 100% distributed asset entries have author/source/rights/hash; no placeholder in release, all content graph refs and locales valid.

Проверка: validator + manifest review + approved art samples.

### NFR-11 — Измеримый паритет

**P4 · product**. All scoped mandatory observed features mapped to test and approved difference; deterministic projection match, statistical equivalence and geometry/motion thresholds agreed before runs. No percentage without denominator.

Проверка: R01–R08, parity matrix, independently approved criteria, human QA.

### NFR-12 — Простота UX

**P2 · UX**. Proposed ≥8/10 new test users finish first order+renovation without external guidance, no ambiguous action or repeated confirmation; measure errors and time, no invented data.

Проверка: 10+ target users, task protocol and recordings with consent; owner acceptance.

### NFR-13 — Энергопотребление и стабильность

**P5 · QA**. Provisional 15min typical session, no thermal warning/crash, battery drain ≤ agreed device baseline + 20%; repeat 3 runs, ambient temp and brightness fixed.

Проверка: native power/frame instrumentation; background resume, WebView context loss.

### NFR-14 — Визуальное качество первого игрового среза

**P0 · product/art · OWNER/PROPOSED**. Визуальная планка владельца — не поздний polish, а обязательное условие продолжения масштабной разработки. Самостоятельная иллюстрированная мобильная игра в едином художественном стиле; первый интерактивный срез поля и чайной по [Art Bible](09_ART_BIBLE.md), без технической эстетики, финальных заглушек или копирования референса. Независимая визуальная приёмка обязательна до масштабирования реализации и контента.

Проверка: на фактических снимках и в интерактивном прогоне все обязательные критерии Art Bible выполнены, независимый рецензент не находит блокирующих дефектов, владелец явно принимает визуальное направление; результаты функциональных и mobile gates сохраняются отдельно. До явного решения gate не пройден.

## Данные, качество и Definition of Done

- Версионируемые схемы предметов/генераторов, экономических правил, заказов, room/scene/decoration, dialogue/story, events, save, locale и asset rights. Один source of truth; derived artifacts generated. Правила совместимости, миграций и тестовые примеры в architecture. Продолжение разработки не должно требовать истории чата.
- Раздельные результаты: research coverage, implemented requirements, validated requirements, content coverage, visual/user acceptance, security, device readiness. Не вычислять общий процент без известного знаменателя. Roadmap, risks, test strategy и acceptance matrix содержат dependency gates. `UNKNOWN` не silently resolved и не mandatory feature без подтверждения/решения.
- Parity: pin reference version/region/level + approved contract; compare deterministic projections, preregister stochastic equivalence tolerances, compare progression metrics and normalized layout/motion; original art distinct. Каждое отличие записать с причиной, статусом, владельцем и approval. Релизный scope freeze не подменять моментальным live контентом; новые главы/ивенты идут отдельными version updates.
- Done для spike: существующие repo, documents, executable tests, actual evidence tied to SHA, missing operations labelled. Done для полного продукта: все утверждённые FR/NFR validated на целевых устройствах, никакой заглушки в финальном art, закрытые critical/high defects, storage/recovery + threat model, rights and privacy checks, независимая visual/UX review, user acceptance. Для external release отдельное approved target/contract/evidence; CI definition ≠ CI pass; no self-signed acceptance.
