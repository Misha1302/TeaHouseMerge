# FR-15 «Уровни, XP и unlocks» — ожидание, записанное до реализации

Ревизия до работ: `1001a5e` (локальная `main` = `origin/main`, дерево чистое).
Владелец поведения: `src/core/model.ts` (чистый reducer + валидация), данные — `src/content/campaign.ts`,
запись — `src/core/save.ts`, показ — `src/presentation/main.ts`. Архитектура не меняется:
одна Session, атомарный CAS, XP не дублируется в UI.

## 1. Что считается «сделано» (проверяемые утверждения)

Каждое утверждение ниже закрывается конкретной командой; формулировки не меняются задним числом.

| # | Утверждение | Чем проверяется |
|---|---|---|
| E1 | Пороги уровней, XP заказа/ремонта и unlocks — данные `src/content/campaign.ts`; правка чисел не требует правки ядра | `tests/progression.test.mjs` (контент читается из `dist/content`), `npm run check:content` |
| E2 | XP = сумма `xp` завершённых заказов и ремонтов по позиции `progress.orders` / `progress.repairs`; поле в сохранении не дублируется | `experience()`; unit: одинаковый progress при разном board даёт одинаковый XP |
| E3 | `threshold−1` / `at` / `above` дают уровень и доступ строго по графу | unit `levelOf`/`unlocked` на границах 29/30/31, 149/150/151, 399/400/401 |
| E4 | XP начисляется один раз: повтор команды STALE, провал сохранения (SAVE), повторный `decode` не меняют ни XP, ни уровень, ни unlocks | unit: `reduce` STALE, `Session` с падающим `SavePort`, двойной `decode` |
| E5 | Награда за уровень = доступ из графа; она выводится из подтверждённого прогресса и потому не может быть выдана дважды; отдельного счётчика наград нет | unit: уровень не растёт без изменения `progress`; `coins` не меняются при повышении уровня |
| E6 | Никакого dead-end: обязательные глаголы (`move`/`generate`/`order`/`repair`/`dialogue`) не зависят от уровня; 9 заказов и 3 ремонта проходимы при любом достижимом XP | существующий сквозной прогон `campaign.test.mjs` (начинается на уровне 1, заканчивается на 4) + unit: `level` не участвует в `ready`/`currentRepair`/`moveReason` |
| E7 | Миграция `garden-1…garden-4` → `garden-5` сохраняет `board`, `coins`, `energy`, `nextId`, `rng`, `pantry`, `discovery`, `decor`, `progress`, `orderDone` (по правилам новой версии) | unit по всем четырём версиям + реальный браузер: полностью пройденный `garden-4` открывается на `garden-5` |
| E8 | Уровень и XP видимы в существующей шапке на 320×740 и 390×844, без горизонтального переполнения и при тексте ×1.5 | `tests/progression_e2e.py`, кадры `level-320x740*.png`, `level-390x844*.png`, осмотр глазами |
| E9 | Открытие уровня сообщается через существующий `#message` (`role=status`, `aria-live=polite`), без модального окна; базовое сообщение действия сохраняется | E2E: `#message` содержит и «Заказ выполнен», и «Новый уровень N» |
| E10 | Ноль регрессий: полное прохождение даёт 190 монет и 9 заказов, как до изменений | `campaign.test.mjs`, `tests/campaign_e2e.py` (существующие проверки не ослабляются) |

## 2. Решения, которые нельзя вывести из референса

Точные пороги и награды Merge Teahouse не подтверждены (R02/R05/R06 открыты,
`docs/research/REFERENCE.md:34-44`). Всё числовое ниже — **авторское решение**
(`AUTHOR_DECISION`), записанное в контенте рядом с данным:

- XP заказа = его монетная награда (12, 18, 24, 36, 60, 20, 28, 46, 54; сумма 298) —
  простая связь «ценность заказа», без скрытых множителей.
- XP ремонта: 20, 40, 60 (сумма 120). Итог главы 418 XP.
- Уровни: L1 `0`, L2 `30`, L3 `150`, L4 `400` (строго возрастающие).
- Unlocks (только необязательные возможности, не гейты):
  L2 `recipe-hint` — подсказка рецепта недостающего предмета в `#hint`;
  L3 `album-hints` — название ненайденного предмета в альбоме;
  L4 `guest-preview` — строка «Далее: гость · заказ» в панели заказа.

## 3. Миграция и честность старого сохранения

Версия контента становится `garden-5`. Новых полей сохранения **нет**: XP и уровень —
чистая функция `progress`, поэтому их нельзя подделать отдельным полем и нельзя начислить
дважды. Миграция `garden-1…garden-4` только переразмечает `content` (и пересчитывает
`orderDone`, как уже делает garden-4) и ничего не начисляет.

Решение по старому сохранению: игрок получает XP **за фактически сыгранные заказы и
ремонты**, а не 0. Обоснование: (1) эти заказы действительно выполнены, обнуление
отнимало бы уже заработанный прогресс и делало уровень зависящим от даты установки;
(2) XP выводится из `progress`, поэтому «доначислить» его повторно невозможно;
(3) полностью пройденный `garden-4` открывается на L4 (418 XP) без изменения монет.

## 4. No dead-end

Граф unlocks в этом срезе информационный: он открывает объяснения и превью, но ни один
обязательный глагол не проверяет уровень. Поэтому любое сохранение — с XP 0, средним или
максимальным — остаётся проходимым. Это осознанное решение: содержание авторского среза
(9 заказов, 3 ремонта) не имеет «лишнего» контента, который можно было бы гейтить без
риска сделать игру непроходимой при мигрированном сохранении. Зафиксировано в
`docs/03_INVARIANTS.md` (I16).

## 5. Ожидаемые проверки (все реально запускаются)

`npm run build`, `typecheck`, `lint`, `check:content`, `npm test`, `npm run test:e2e`
(включая новый `tests/progression_e2e.py`), плюс осмотр кадров 390×844 и 320×740
(обычный и текст ×1.5) и кадра сообщения о новом уровне.

## 6. Что остаётся NOT_RUN

- Паритет с установленной Merge Teahouse (R02/R05/R06): числа помечены AUTHOR_DECISION.
- Физический телефон и APK: только Chromium/Playwright на loopback.
- Приёмка владельцем: `user_acceptance = NOT_RUN`.

## 7. Результат (заполнено после прогона)

Проверки запущены локально (Node 22.22.2, Chromium 143.0.7499.4 из Playwright 1.57):

- `npm run lint` → `Fitness OK (17 modules); static guard, not a proof of all mutations`.
- `npm run typecheck` → без ошибок.
- `npm run check:content` → `# tests 2 / # pass 2 / # fail 0`.
- `npm test` → `# tests 51 / # pass 51 / # fail 0`.
- `npm run test:e2e` → exit 0; все прежние сценарии PASS плюс новые:
  `PASS level up announced once in #message: 'Чайная обновлена. Новая клетка открыта! · Новый уровень 2 «Помощник» · Подсказка рецепта'`,
  `PASS new player: 12 XP stays at level 1, 32 XP reaches level 2, recipe hint unlocks, reload keeps it`,
  `PASS 320 px with level bar and ×1.5 text: no horizontal overflow, rank 144 px`,
  `PASS nine orders and three repairs raise ['Уровень 1', 'Уровень 2', 'Уровень 3', 'Уровень 4'] and end at 418 XP, 190 coins`,
  `PASS played garden-4 record reopens on garden-5 at level 4 / 418 XP with every field intact`.
- `python3 scripts/art_pipeline.py --verify` → `PASS: 14 generated files reproducible`; `tests/art_gallery.py`,
  `tests/feedback_e2e.py`, `tests/renderer_gestures.py`, `scripts/renderer_benchmark.py` — PASS (регрессии нет).

Кадры осмотрены глазами: `evidence/level-390x844-initial.png`, `level-390x844-threshold-1.png`,
`level-390x844-level-up.png`, `level-390x844-hint.png`, `level-390x844-complete.png`,
`level-320x740-initial.png`, `level-320x740-text150.png`, `level-320x740-old-save.png`.
Уровень и XP читаются в шапке, при 320 px и ×1.5 текст не переполняет по горизонтали и не выходит из шапки.

Фактические изменения:
- `src/content/campaign.ts`: версия `garden-5`, `xp` у заказов/ремонтов, блок `progression` с `AUTHOR_DECISION`-комментарием.
- `src/core/model.ts`: типы `Level/Unlock/Progression`, `experience`/`standing`/`hasUnlock`, валидация графа и XP.
- `src/core/save.ts`: лестница `garden-1…garden-5`, `definitionAt` снимает `xp`/`progression` у старых версий.
- `src/presentation/main.ts`, `index.html`, `style.css`: уровень/XP в шапке, сообщение об уровне, три открытия.
- `tests/progression.test.mjs`, `tests/progression_e2e.py`; `tests/collection.test.mjs` и `tests/guests.test.mjs`
  обновлены только на новую метку версии; `package.json` — новый сценарий в `test:e2e`.
