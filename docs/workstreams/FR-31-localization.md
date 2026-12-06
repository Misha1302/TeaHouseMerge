# FR-31 «Локализация и контентные версии» — ожидание, записанное до реализации

Ревизия до работ: `589cf91` (локальная `main` = `origin/main`, дерево чистое).
Владелец поведения: слой локализации `src/content/locales.ts` (ключи контента, RU — канон из
`campaign.ts`, EN — авторская таблица), `src/presentation/locales.ts` (ключи интерфейса),
`src/presentation/i18n.ts` (движок: выбор строки, плюрализация, fallback), настройка языка —
`src/platform/preferences.ts` (отдельная запись настроек, вне `State`). Архитектура не меняется:
одна Session, один SavePort прогресса, `garden-5` и схема сохранения прогресса не трогаются.

## 1. Что считается «сделано» (проверяемые утверждения)

Каждое утверждение закрывается конкретной командой; формулировки не меняются задним числом.

| # | Утверждение | Чем проверяется |
|---|---|---|
| E1 | Все пользовательские строки игры читаются только через `t(key)`: подписи, `aria-label`, тексты ошибок, сообщения статуса, названия предметов, заказы, речь/ответы гостей, комнаты, диалоги, титулы уровней. Статическая разметка адресует строки ключами (`data-i18n`, `data-i18n-aria`), а не литералами в TS | `grep` по `src/presentation/main.ts` на кириллицу (пусто); `tests/localization_e2e.py` — скан видимого DOM в EN |
| E2 | RU и EN — два набора с одинаковыми ключами; ключи контента выводятся из `campaign.ts` (RU — канон), EN — отдельная таблица | unit `tests/localization.test.mjs`: `missingKeys()` пуст; каждый предмет/заказ/гость/ремонт/диалог/коллекция/украшение/уровень/unlock имеет ключ |
| E3 | Fallback: отсутствующий в выбранной локали ключ даёт русскую строку, не `undefined`, не пустоту и не сам ключ | unit: переводчик `en` с удалённым ключом возвращает RU-значение; `tests/localization_e2e.py` — тот же вызов на собранном модуле |
| E4 | Плюрализация — функция правил языка, а не строка-исключение. RU: 1 монета / 2 монеты / 5 монет, 1 очко / 2 очка / 5 очков; EN — отдельная форма (1 coin / 2 coins / 5 coins) | unit `pluralCategory`/`t` на 1/2/5 (и 11/12/21); `tests/localization_e2e.py` — те же значения на собранном бандле |
| E5 | Язык — поле записи настроек (`teahouse-preferences`/`settings`), а не прогресса; дефолт русский; отсутствующее/битое поле даёт русский | unit `tests/preferences.test.mjs`; `tests/settings_e2e.py` (набор полей прогресса без настроек) |
| E6 | Переключение RU→EN применяется без reload: `<html lang>`, заголовок вкладки, статические подписи, динамические подписи меняются сразу | `tests/localization_e2e.py` |
| E7 | Выбор языка сохраняется и восстанавливается после reload; очистка прогресса язык не сбрасывает; удаление настроек прогресс не трогает | `tests/localization_e2e.py` (IndexedDB обеих баз) |
| E8 | Переключение языка не меняет `revision` записи прогресса и не пишет в неё | `tests/localization_e2e.py`: `revision` до/после равен, в записи прогресса нет поля языка |
| E9 | В EN-режиме в видимых текстах и доступных именах нет кириллицы: имена гостей транслитерированы (Mei, Han, Lin, Yun, Bo) | `tests/localization_e2e.py` — скан `textContent`, `aria-label`, `title` видимых узлов |
| E10 | Переключатель доступен: подпись группы на текущем языке, `aria-pressed` на кнопках, цель ≥44 px, переключение с клавиатуры (Tab + Enter/Space), фокус остаётся на кнопке | `tests/localization_e2e.py` |
| E11 | 320×740 и текст ×1.5 в RU и EN: нет горизонтального переполнения документа и обрезки подписей | `tests/localization_e2e.py` (замер + кадры) |
| E12 | Сохранение прогресса не изменилось: `schema: 1`, `content: garden-5`, `CONTENT_ORDER` прежний; старые записи открываются, новых версий контента нет | `tests/progression.test.mjs`, `tests/pantry.test.mjs`, `tests/guests.test.mjs` без правок логики; `tests/localization_e2e.py` — reload старой записи |
| E13 | Ноль регрессий: 54 unit-теста не уменьшились, все 41 существующий e2e-сценарий зелёный, полный `scripts/verify.py` — 11/11 | `npm run build`, `typecheck`, `lint`, `check:content`, `npm test`, `npm run test:e2e`, `python3 scripts/verify.py` |
| E14 | Кадры 390×844 RU/EN и 320×740 EN при ×1.5 осмотрены глазами: подписи читаются, вёрстка не «поехала» | ручной осмотр PNG из `evidence/`, пакет `docs/visual-audit/review-<sha>/` |

## 2. Границы и честность

- Переводится интерфейс игры (`index.html`, `src/presentation/*`), контент главы и тексты ошибок.
  Комментарии в коде не переводятся.
- `fixture.html`/`src/presentation/fixture-main.ts` — помеченный «архитектурный прототип», не игра;
  его подписи остаются русскими, ошибки идут через тот же слой с локалью `ru`. Это сознательное
  исключение из E1 и записано в отчёте.
- Собственные имена: Мэй/Хан/Линь/Юнь/Бо передаются как Mei/Han/Lin/Yun/Bo — так EN-режим не
  содержит кириллицы и не нуждается в исключениях сканера.
- Языки: только RU и EN. Другие языки контракта — после решения владельца, не выдумываются.
- EN-тексты — собственный авторский перевод, не копия чужих строк; термины держит таблица
  терминов в разделе 3.

## 3. Таблица терминов (EN)

| RU | EN | Примечание |
|---|---|---|
| Чайный сад (игра) | Tea Garden | заголовок вкладки |
| чайная (помещение) | tea house | не «teahouse»/«cafe» |
| чайный стол | tea table | название поля |
| гость | guest | |
| заказ | order | |
| чашка чая | cup of tea | |
| чайник | tea pot | |
| чайный поднос | tea tray | |
| чайный сервиз | tea set | |
| кладовая | pantry | |
| альбом находок | discovery album | |
| находка | discovery | |
| ремонт / восстановление | repair / restoration | «repair» — действие, «restoration» — подпись экрана |
| украшение | decoration | |
| коллекция | collection | |
| награда | reward | |
| уровень (игрока) | level | |
| ступень (предмета) | tier | отдельно от level |
| опыт | XP | единица не склоняется |
| энергия | energy | |
| монета | coin | плюрализация |
| клетка поля | cell | |
| поле | board | |
| генератор | maker | кнопки «Brew tea» / «Knead dough» |
| подсказка рецепта | recipe hint | |
| следующий гость | next guest | |

## 4. Решения, которые нельзя вывести из референса

- Дефолт языка — русский (игра и весь существующий текст русские).
- Носитель языка для обзора «narrative grammar reviewed» недоступен: это `NOT_RUN`, а не «проверено».
- Язык хранится в той же записи настроек, что звук и движение (schema 1, поле аддитивное), чтобы
  очистка прогресса его не сбрасывала; схема прогресса не меняется.

## 5. Ожидаемые проверки (все реально запускаются)

`npm run build`, `typecheck`, `lint`, `check:content`, `npm test`, `npm run test:e2e`
(включая новый `tests/localization_e2e.py`), осмотр кадров 390×844 RU/EN и 320×740 EN (×1.5),
`python3 scripts/verify.py` на чистом дереве после коммита.

## 6. Что остаётся NOT_RUN

- «Narrative grammar reviewed» носителем: носителя нет, обзор не проводился.
- Физический телефон/APK: только Chromium/Playwright на loopback.
- Другие языки, кроме RU/EN.
- Приёмка владельцем: `user_acceptance = NOT_RUN`.

## 7. Результат (заполнено после прогона)

Ниже — только фактически выполненные проверки, см. отчёт сессии и `receipt.json` пакета.

### 7.1 Что изменено (файл → что)

- `src/content/locales.ts` (новый) — RU-каталог контента, выведенный из `campaign.ts` (канон),
  EN-таблица с теми же ключами, `pluralCategory`/`plural`, `translate` с fallback на RU,
  плюрально-зависимые `missingKeys`/`orphanKeys`, аксессоры ключей и `dialogueSpeaker`.
- `src/presentation/locales.ts` (новый) — каталог интерфейса RU/EN: подписи, `ui.language`,
  имена кнопок языка и их `aria-label`, `error.*`.
- `src/presentation/i18n.ts` (новый) — `createTranslator` (`t`, `count`), объединённый `catalogs`,
  `untranslatedKeys`.
- `src/platform/preferences.ts` — поле `language: 'ru' | 'en'` в схеме 1 (аддитивное),
  `DEFAULT_PREFERENCES.language = 'ru'`, нормализация: неизвестное/битое → `'ru'`.
- `src/presentation/main.ts` — все пользовательские строки через `tr.t`/`tr.count`; статический
  текст через `data-i18n`/`data-i18n-aria`; `chooseLanguage`/`applyLanguage`/`applyStaticText`;
  язык применяется до первого кадра в `boot()`; `dataset.guest` теперь id гостя, не имя.
- `src/presentation/messages.ts` — `errors` выводится из тех же `ui.ru` `error.*`, чтобы
  прототип и игра не расходились в формулировке.
- `index.html` — статические строки заменены ключами, добавлен переключатель языка
  (`#settings-lang-ru` / `#settings-lang-en`, `role="group"`, `aria-pressed`).
- `style.css` — `.language-switch` (цели ≥44 px, залитое нажатое состояние) и
  `nav{flex-wrap:wrap}`: при 320 px с текстом ×1.5 подписи не влезают в одну строку, панель
  переносится на вторую строку, документ остаётся 320 px (раньше он растягивался до 365 px).
- `tests/localization.test.mjs` (новый) — 10 unit-тестов.
- `tests/localization_e2e.py` (новый) — 6 браузерных сценариев.
- `tests/preferences.test.mjs`, `tests/settings_e2e.py` — новые ожидания (язык в настройках,
  порядок Tab, набор полей прогресса без языка).
- `package.json` — `test:e2e` дописывает `tests/localization_e2e.py`.
- `docs/requirements.json`, `docs/06_ACCEPTANCE_MATRIX.md`, `docs/research/PARITY_MATRIX.md` —
  FR-31/T-FR-31 → `PARTIAL` с локатором проверок; `user_acceptance` остаётся `NOT_RUN`.

### 7.2 Фактически выполненные проверки

| Команда | Результат |
|---|---|
| `npm run build` | собрано, `dist/assets/phaser-*.js 1 368.00 kB` (gzip 357.36 kB) |
| `npm run typecheck` | `tsc --noEmit`, без вывода ошибок |
| `npm run lint` | `Fitness OK (23 modules); static guard, not a proof of all mutations` |
| `npm run check:content` | `# tests 2 / # pass 2 / # fail 0` |
| `npm test` | `# tests 64 / # pass 64 / # fail 0` (было 54; +10 localization) |
| `npm run test:e2e` | 47 строк `PASS`: 41 существующих сценариев + 6 новых |

Новые e2e-сценарии (`tests/localization_e2e.py`), все `PASS`:

1. `language RU→EN without reload, saved apart from progress, survives reload and progress reset`
2. `catalogs from the built bundle: 0 missing/orphan EN keys, fallback, plurals ['очко опыта', 'очка опыта', 'очков опыта', 'очков опыта', 'очко опыта']`
3. `no visible Cyrillic in EN on board, room and every dialog; RU control finds it`
4. `keyboard: Tab reaches the switch, Enter/Space toggle it in place, ≥44 px targets`
5. `320 px and ×1.5 text in RU and EN: no overflow, no clipped labels, panel inside`
6. `continuous recording: RU→EN applied live, an order served in English, the switch kept`

Новые unit-тесты (`tests/localization.test.mjs`), 10/10 `PASS`: непересекающиеся префиксы
ключей, RU-ключи покрывают `campaign.ts`, нет отсутствующих/лишних/пустых EN-ключей, fallback,
плейсхолдеры, категории плюрализации RU (1/2/5/11/12/21), счётные существительные в живых
предложениях, говорящий берётся из RU-канона, кириллицы в EN-каталоге нет.

### 7.3 Замер 320×740 при тексте ×1.5 (Playwright, `document.documentElement.scrollWidth`)

| Язык | scrollWidth | Строк в нижней панели | Обрезанных подписей |
|---|---|---|---|
| RU | 320 | 2 | 0 |
| EN | 320 | 2 | 0 |

Больше 320 px документ не становится ни в одном из проверенных размеров 360/390/430/768 —
там панель остаётся в одну строку, как и до работы (ширины кнопок совпадают с baseline
побайтово: 92/92/101 px при 320 px, 115/115/124 при 390 px).

### 7.4 Осмотренные кадры (`evidence/`, в пакет копируются)

| Файл | Размер | Байт |
|---|---|---|
| `localization-390x844-ru.png` | 390×845 | 313 186 |
| `localization-390x844-ru-panel.png` | 390×845 | 146 061 |
| `localization-390x844-en.png` | 390×845 | 309 131 |
| `localization-390x844-en-panel.png` | 390×845 | 140 138 |
| `localization-390x844-en-room.png` | 390×844 | 350 149 |
| `localization-320x740-text150-ru.png` | 320×1076 | 188 137 |
| `localization-320x740-text150-en.png` | 320×982 | 172 100 |
| `localization-320x740-text150-en-board.png` | 320×982 | 262 050 |
| `localization-switch.webm` | 390×844, vp8 | 719 963 |

Осмотрено глазами: RU и EN на 390×844 (стол, панель настроек, чайная), 320×740 при ×1.5 в обоих
языках. Текст читается, обрезки нет; в EN-панели видна залитая кнопка `English`, в RU — `Русский`;
при ×1.5 в EN «Tea table»/«Tea house» переносятся внутри кнопки, а не обрезаются. Найденный
дефект baseline (документ 365 px при 320 px ×1.5) закрыт переносом панели навигации.

Пакет для владельца: `docs/visual-audit/review-9ba1901/` — кадры, видео, `receipt.json`
(sha256/байты/пиксели каждого файла) и `OWNER_RU.md`; ссылка добавлена в README.

### 7.5 Что сознательно не переводилось

- `fixture.html` / `src/presentation/fixture-main.ts` / `spike.tsx` — архитектурный прототип,
  не игра; подписи остаются русскими, тексты ошибок берутся из локали `ru`.
- Имена собственные в EN — транслитерация (Mei, Han, Lin, Yun, Bo), не перевод.
- Комментарии в коде и документы (`docs/**`) не переводятся.
