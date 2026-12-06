# Acceptance matrix

**Product acceptance NOT_RUN.** Реестр `requirements.json` — stable ID and task owner/dependencies/criteria. Tested revision and actual evidence are stored in external evidence receipt after commit (no self-referential SHA). `IMPLEMENTED` ≠ validated. `PARTIAL` has explicit scope; current local tests cannot validate full FR.

Исходная проверка A1–A8 относится к `c1d4de391ccb254e8a2026702a17dd0353d5afe7`. Проверены 13 unit/content tests, mutation probe, браузерные действия, 8 снимков исходного интерфейса и 30 снимков сравнительного стенда. Для A8 чистый клон bundle прошёл fsck; все 52 файла ZIP совпали с ревизией, в распакованном ZIP прошли npm ci и 13 тестов. [Локальные измерения](measurements/c1d4de3/desktop.json) · [CI и браузерные артефакты](https://github.com/Misha1302/TeaHouseMerge/actions/runs/47425502901).

## Два уровня статуса — не противоречие

В таблице два разных типа строк, и `VALIDATED` в них означает разное. Их нельзя сравнивать напрямую:

- **Приёмочные задачи `T-A*`** проверяют **механизм** (детерминированное ядро, сохранение, сборку) на конкретной
  ревизии. `T-A2 VALIDATED` на `c1d4de3` означает: редьюсер, негативные действия, дифференциальный оракул и
  mutation probe существовали и были прогнаны — это зафиксировано в `T-A2.tested_revision`.
- **Требования продукта `T-FR-*`** проверяют **полноту требования**, включая параметры оригинала, которых у нас
  нет, и решение владельца. `T-FR-06 PLANNED` означает: механизм есть, но требование не закрыто,
  потому что эталонные параметры Merge Teahouse (R01–R08) не исследованы и внедрение не подтверждено владельцем.
  `T-FR-03/04/05` стоят на `PARTIAL`: их правила проверены на реальной 36-клеточной доске (`d7bd2e6`),
  но эталонный размер, special merges, swap и undo ждут R02 и решения владельца.

Поэтому `T-A2 VALIDATED` и `T-FR-06 PLANNED` одновременно — верное состояние, а не ошибка реестра.
Повышать `T-FR-06` до `VALIDATED` вслед за `T-A2` было бы подменой: это разные критерии готовности.
Правило: `T-A*` не повышает статус требования, а `T-FR-*` не понижает уже проверенный механизм.

| Task | FR/NFR | Observable deliverable | Status at commit | Check / blocker |
|---|---|---|---|---|
| T-A1 | NFR-01, NFR-09, FR-33 | Build, typecheck, fitness, content checks | VALIDATED | npm ci; npm run typecheck; npm run lint; npm run check:content; npm run build; see evidence receipt |
| T-A2 | FR-03, FR-04, FR-05, FR-06, NFR-02 | Deterministic core, negative actions, oracle and mutation probe | VALIDATED | npm run test; python3 scripts/mutation.py; see evidence receipt |
| T-A3 | FR-09, FR-10, FR-12, FR-13 | Synthetic generator/order/timer and HUD | VALIDATED | npm run test:e2e; revision-bound receipt and screenshots |
| T-A4 | FR-01, FR-24, NFR-07 | SavePort + IDB + reload and race tests | VALIDATED | npm run test:e2e; revision-bound receipt and screenshots |
| T-A5 | FR-04, FR-26, FR-32, NFR-06 | 4 viewports, keyboard/touch, actual screenshot inspection | VALIDATED | npm run test:e2e; revision-bound receipt and screenshots |
| T-A6 | NFR-03, NFR-04, FR-34 | Renderer experiment and mobile comparison | PARTIAL | 33f47f5: WebGL recovery CI; b9e1bfc: three visible rooms in Android emulator; e539214: 60 persisted moves per adapter in CI and Android Chrome emulator; 73e4b31: WebView emulator with native display, room, 60 moves and reload for each adapter; physical mobile pending |
| T-A7 | NFR-11 | Reference/TZ/trace integrity | PARTIAL | 8c28761: S15/S16 public playback and O16 order feedback; controlled R01–R08 pending |
| T-A8 | NFR-09 | Local git + clean bundle/source archive | VALIDATED | git status; git bundle verify; clean extract tests; see evidence receipt |
| T-FR-01 | FR-01 | Запуск и возобновление | PARTIAL | npm run test; npm run test:e2e; tests/resume_e2e.py; tested c5eb594, 68 PASS; reference parity (R02) and owner acceptance pending |
| T-FR-02 | FR-02 | Обучение первому циклу | PLANNED | PLANNED: scenario in acceptance; reference/implementation/owner approval as applicable |
| T-FR-03 | FR-03 | Поле и состояние клеток | PARTIAL | board.test.mjs + board_locked_e2e.py tested d7bd2e6 (36-cell shipped board, exactly 29/34/35 locked with disabled+aria, drag into them changes nothing, full board refuses FULL without energy/RNG, borders refused); reference size after R02 pending |
| T-FR-04 | FR-04 | Объединение предметов | PARTIAL | board.test.mjs tested d7bd2e6 (all 1296 move pairs on the real 36-cell board agree with an independent model; chain top tea-set refuses PAIR; every tier below merges into its successor; refusals lose no item or id); special merges await R02 |
| T-FR-05 | FR-05 | Перенос, отмена и lock/unlock | PARTIAL | board.test.mjs + renderer_gestures.py + board_locked_e2e.py tested d7bd2e6 (identity preserved, Escape/outside/cancel/stale drag on both renderers, locked target unusable); swap/undo/unlock await R02 rules |
| T-FR-06 | FR-06 | Генераторы и RNG | PARTIAL | npm test; test:e2e; tests/generators.test.mjs; tested 39999cf (one item, exact cost, FULL/ENERGY refusal, seed repeat, real weights); generator charge/cooldown not implemented, R03/R04 params pending |
| T-FR-07 | FR-07 | Цепочки и special items | PLANNED | PLANNED: R01–R08 / scenario in acceptance; reference/implementation/owner approval as applicable |
| T-FR-08 | FR-08 | Инвентарь, удаление и переполнение | PARTIAL | Кладовая, ID и переполнение; прочие операции остаются открыты. |
| T-FR-09 | FR-09 | Заказы: представление и eligibility | PARTIAL | Гость и его речь — данные заказа; имена и портреты проверяются валидатором контента. tests/guests.test.mjs; tests/guest_e2e.py. Прочие условия R05 и production-параметры открыты. |
| T-FR-10 | FR-10 | Выдача заказа | PARTIAL | Отказ без предметов, расход только нужных ID, однократная выплата, STALE и несостоявшийся save проверены unit и реальной игрой. tests/guests.test.mjs; tests/guest_e2e.py. XP и production-параметры открыты. |
| T-FR-11 | FR-11 | Обновление и выбор заказов | PARTIAL | orders.test.mjs tested df6819f (unreachable required item refused, order wider than the board refused, reachable not refused incl. secondary generator chains, unique ids, first order equals the order contract, independent reachability recomputation); R05 reproducibility NOT_RUN; order swap/cancel/timer not implemented |
| T-FR-12 | FR-12 | Энергия, заряд и дедлайны | PARTIAL | energy_e2e 6 scenarios tested 7a79a8b (reason shown, ticking countdown, no false hint, aria-disabled, self-return on deadline, no countdown at cap, RU/EN); N1/N2/N4 fired, N3 not isolated (cap guarded by validateState); charges/cooldown absent; economy numbers AUTHOR_DECISION |
| T-FR-13 | FR-13 | Валюты и баланс | PARTIAL | currency.test.mjs tested a49f51a (exact deltas per source/sink, balance always equals history, tampered balance refused both directions, collection rewards counted, replay pays once, 400 mixed commands without drift or negative balance); unaffordable repair forbidden by content so the shortfall branch is unreachable; premium currency/prices await R03/R05/R06 |
| T-FR-14 | FR-14 | Коллекции и discovery | PARTIAL | Альбом, миграция частичной истории и однократные награды. |
| T-FR-15 | FR-15 | Уровни, XP и unlocks | PARTIAL | Пороги/XP/unlocks — контент, XP — проекция progress, однократность при STALE/SAVE/reload и миграция garden-1…garden-4 проверены unit; уровень 1→4, сообщение и 320 px — реальной игрой. tests/progression.test.mjs; tests/progression_e2e.py. Числа — AUTHOR_DECISION, паритет открыт. |
| T-FR-16 | FR-16 | Темп прогрессии и цели | PLANNED | PLANNED: R01–R08 / scenario in acceptance; reference/implementation/owner approval as applicable |
| T-FR-17 | FR-17 | Восстановление чайной | PARTIAL | Три ремонта первой авторской главы. |
| T-FR-18 | FR-18 | Декорации и камера | PARTIAL | Один слот, три варианта и сохранение после следующего ремонта; дальнейшие комнаты и камера открыты. |
| T-FR-19 | FR-19 | Сюжетные главы и диалоги | PARTIAL | Диалоги пяти гостей, речь и ответ каждого, возврат Юнь с продолжением просьбы и сохранение позиции; старое сохранение шести заказов открывает новых клиентов. tests/guest_e2e.py. Следующие главы открыты. |
| T-FR-20 | FR-20 | Персонажи, отношения и выбор | PARTIAL | Пять персонажей с отдельной причиной прихода и манерой речи, проверены валидатором; relationship/choice не реализованы. Портреты Юнь и Бо — временные (VIS-11). tests/guests.test.mjs. |
| T-FR-21 | FR-21 | События: отдельное поле | PLANNED | PLANNED: scenario in acceptance; reference/implementation/owner approval as applicable |
| T-FR-22 | FR-22 | События: очки, обмен, карты | PLANNED | PLANNED: scenario in acceptance; reference/implementation/owner approval as applicable |
| T-FR-23 | FR-23 | События: календарь и ежедневные/соревновательные механики | PLANNED | PLANNED: R01–R08 / scenario in acceptance; reference/implementation/owner approval as applicable |
| T-FR-24 | FR-24 | Сохранение, reload, восстановление | PARTIAL | npm test; test:e2e; tests/recovery_e2e.py 9 scenarios tested 42226db; R9 failed write offers #save-reload, destructive controls hidden (N7 on b88ed54); export/restore, auto-repair, owner wording pending |
| T-FR-25 | FR-25 | Офлайн и прерывания | PARTIAL | Офлайн и process death в Android-эмуляторе на 5fbab81; физический gate открыт. |
| T-FR-26 | FR-26 | Настройки, звук, доступность | PARTIAL | Отдельная запись настроек (вне progress), 3 процедурных сигнала с mute/volume, принудительный reduced motion, панель с клавиатуры и одним пальцем, reload и дефолты при порче, 320 px/×1.5 — unit + реальная игра. tests/preferences.test.mjs; tests/settings_e2e.py. Звук — образец до FR-32; язык реализован в FR-31; музыка и haptics открыты. |
| T-FR-27 | FR-27 | Поддержка и приватность | PLANNED | PLANNED: scenario in acceptance; reference/implementation/owner approval as applicable |
| T-FR-28 | FR-28 | Аккаунт и синхронизация (условно) | PLANNED | PLANNED: R01–R08 / scenario in acceptance; reference/implementation/owner approval as applicable |
| T-FR-29 | FR-29 | Магазин и покупки (условно) | PLANNED | PLANNED: scenario in acceptance; reference/implementation/owner approval as applicable |
| T-FR-30 | FR-30 | Реклама и награды (условно) | PLANNED | PLANNED: scenario in acceptance; reference/implementation/owner approval as applicable |
| T-FR-31 | FR-31 | Локализация и контентные версии | PARTIAL | RU/EN через ключи, EN — авторская таблица, плюрализация по правилам языка (1/2/5), fallback на RU, язык — поле отдельной записи настроек вне прогресса, переключение без reload и после reload, отсутствие кириллицы в EN, 320 px/×1.5 и клавиатура. tests/localization.test.mjs; tests/localization_e2e.py; tests/preferences.test.mjs. «Narrative grammar reviewed» носителем — NOT_RUN. |
| T-FR-32 | FR-32 | Арт, анимация и аудио | PLANNED | npm run test; npm run test:e2e; reference parameters and production implementation pending |
| T-FR-33 | FR-33 | Инструменты контентного производства | PLANNED | npm run test; npm run test:e2e; reference parameters and production implementation pending |
| T-FR-34 | FR-34 | Мобильная упаковка | PLANNED | PLANNED: scenario in acceptance; reference/implementation/owner approval as applicable |
| T-FR-35 | FR-35 | Новые гости с собственными заказами и возвратом | PARTIAL | Реальная игра от появления Юнь/Бо до выдачи, продолжение просьбы, перезапуск с активным заказом и миграция шести заказов. tests/guests.test.mjs; tests/guest_e2e.py. Портреты — временный вектор (VIS-11). |
| T-NFR-01 | NFR-01 | Единый владелец состояния | PARTIAL | npm run lint; npm test; test:e2e; tested 984f4d2 (all import forms checked including side-effect, web storage banned everywhere, single display ticker with list freshness); M1/M2/M3 negative controls; static guard only |
| T-NFR-02 | NFR-02 | Детерминизм и атомарность | PARTIAL | npm test; tests/atomicity.test.mjs 6 scenarios tested 64b3829 (15 reachable rejections return the same snapshot, no input mutation, replay equal, revision +1, 12 effects reachable); M1/M2/M3 negative controls; I13-I15 release gates remain PLANNED |
| T-NFR-03 | NFR-03 | Производительность кадра | PLANNED | PLANNED: native profiling p95 and dropped frames, fixed build/scene; full product/device/browser/reference validation outstanding |
| T-NFR-04 | NFR-04 | Отзывчивость ввода | PLANNED | PLANNED: high-speed capture/performance markers, touch/mouse; full product/device/browser/reference validation outstanding |
| T-NFR-05 | NFR-05 | Запуск и память | PLANNED | PLANNED: actual Android/iOS traces, offline and resource-load cases; revise budgets with owner; full product/device/browser/reference validation outstanding |
| T-NFR-06 | NFR-06 | Адаптация экрана и доступность | PLANNED | PLANNED: Playwright geometry/screenshots + real device, keyboard/accessibility audit; full product/device/browser/reference validation outstanding |
| T-NFR-07 | NFR-07 | Сохранность данных | PARTIAL | npm test; save_fixtures.test.mjs tested 7a79a8b (3 real old-build saves migrate with every field preserved, no coins/XP granted; R4 refuses unknown versions); old migration test proven tautological; physical kill/eviction NOT_RUN |
| T-NFR-08 | NFR-08 | Безопасность и приватность | PLANNED | PLANNED: secret/dependency scan, security review, sandbox replay, data-flow audit; full product/device/browser/reference validation outstanding |
| T-NFR-09 | NFR-09 | Воспроизводимость разработки | PARTIAL | npm run lint (scripts/toolchain.py pins node/lock/CI/python); tested 840e560; local node drift recorded, clean-clone proof and physical gate pending |
| T-NFR-10 | NFR-10 | Качество контента и права | PLANNED | PLANNED: validator + manifest review + approved art samples; full product/device/browser/reference validation outstanding |
| T-NFR-11 | NFR-11 | Измеримый паритет | PLANNED | PLANNED: R01–R08, parity matrix, independently approved criteria, human QA; full product/device/browser/reference validation outstanding |
| T-NFR-12 | NFR-12 | Простота UX | PLANNED | PLANNED: 10+ target users, task protocol and recordings with consent; owner acceptance; full product/device/browser/reference validation outstanding |
| T-NFR-13 | NFR-13 | Энергопотребление и стабильность | PLANNED | PLANNED: native power/frame instrumentation; background resume, WebView context loss; full product/device/browser/reference validation outstanding |

| T-VISUAL-SLICE | NFR-14 | Интерактивный первый срез: поле и чайная | PARTIAL | Actual browser/screenshots + functional regression + rights review; [Art Bible](09_ART_BIBLE.md) |
| T-VISUAL-GATE | NFR-14 | Независимая визуальная оценка и решение владельца | PARTIAL | Независимые отчёты для 89d87c8 и 5fbab81, owner approval NOT_RUN |

Owner acceptance separate NOT_RUN for each task. See `08_TEST_STRATEGY.md` for fixed A1–A8 criteria; no signed external release receipt.

| Актуализированный срез | Состояние | Свидетельство и граница |
|---|---|---|
| T-VISUAL-SLICE, T-VISUAL-GATE | PARTIAL | Реальные кадры, независимое ревью, исправления touch и текстовой вёрстки. [Повтор на 5fbab81](visual-audit/review-5fbab81/REVIEW_RU.md). Решение владельца открыто. |
| T-FR-08, T-FR-14, T-FR-17, T-FR-19 | PARTIAL | Кладовая и альбом с миграцией, смена участка, диалоги и прохождение первой авторской главы. [CI на 3af07c9](https://github.com/Misha1302/TeaHouseMerge/actions/runs/47459184790). |
| T-FR-09, T-FR-10, T-FR-20, T-FR-35 | PARTIAL | Новые гости Юнь и Бо, речь и ответ как данные заказа, однократная выплата, перезапуск с активным заказом, возврат с продолжением и открытие новых клиентов в сохранении шести заказов. `tests/guests.test.mjs`, `tests/guest_e2e.py`. Портреты — временный вектор (VIS-11); приёмка владельца NOT_RUN. |
| T-FR-25 | PARTIAL | [Офлайн и process death на 5fbab81](measurements/5fbab81/android.md). Чистая нативная визуальная проверка и физический телефон открыты. |

На `cee6249` T-FR-18 PARTIAL: три состояния декора отдельного слота, привязка к перспективе стола после второго и третьего ремонта, сохранение выбора и удаление. Полный цикл, альбом, художественные экраны и независимое ревью связаны с той же ревизией. [Материалы для владельца](visual-audit/review-cee6249/OWNER_RU.md).

На текущей ревизии T-FR-26 PARTIAL: настройки живут отдельной записью и не входят в `State`; три собственных сигнала уважают mute/volume и инициализируются только по жесту; игрок может принудительно уменьшить движение. Панель открывается с клавиатуры и одним пальцем, сохраняется после reload и берёт дефолты при порче записи. `tests/preferences.test.mjs`, `tests/settings_e2e.py`. Звук — образец до FR-32; язык реализован в FR-31; музыка и haptics открыты.

На текущей ревизии T-FR-31 PARTIAL: RU — канон контента и интерфейса, EN — авторская таблица с теми же ключами; кириллица в EN-режиме отсутствует (имена гостей транслитерированы). Плюрализация выбирается функцией правил языка (1 монета / 2 монеты / 5 монет, 1 очко / 2 очка / 5 очков), отсутствующий ключ даёт русскую строку. Язык хранится в записи настроек вне прогресса, переключается без reload и восстанавливается после reload; очистка прогресса язык не сбрасывает, схема и `garden-5` не менялись. `tests/localization.test.mjs`, `tests/localization_e2e.py`. Обзор «narrative grammar reviewed» носителем и приёмка владельца — NOT_RUN; другие языки не заявлены. [Материалы для владельца](visual-audit/review-9ba1901/OWNER_RU.md).
