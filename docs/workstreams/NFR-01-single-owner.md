# NFR-01 — единый владелец состояния: границы как машинная проверка

Контракт NFR-01: «Все mutation через typed command/reducer, publish after save; 0 external core
imports/second store; no per-entity polling». Проверки — fitness + review + replay.

## Что проверено до этой работы

`scripts/fitness.mjs` (запускается в `npm run lint`) уже держит:

- единственный вход изменения — reducer: `presentation` не импортирует `reduce`, не пишет
  `.snapshot =`;
- `core` не импортирует ничего вне `core` и не трогает `document/window/indexedDB/localStorage/
  fetch/Date.now()/Math.random()`;
- `content` может зависеть только от `core`/`content`, `platform` — только от `core`/`platform`.

Замер на `64b3829` подтвердил, что **де-факто** контракт соблюдён: 12 dispatch-типов ровно
совпадают с union `Command`, прямых присваиваний `session.snapshot` нет, `session.dispatch`
коммитит **до** публикации нового снимка, `localStorage`/`sessionStorage` в `src/` не
встречаются, `setInterval` ровно один.

## Пробелы самой проверки (каждый воспроизведён мутацией)

- **F1. Side-effect import не проверяется.** `import '../platform/storage.js'` в `core`
  проходит fitness молча: регулярка ищет `from …` или `import(…)`, а форма `import '…'` без
  `from` в неё не попадает. Именованный `import { openSave } from '../platform/storage.js'`
  падает правильно (`'platform' !== 'core'`).
- **F2. `localStorage` запрещён только в `core` и вне `platform`.** Проверка `group!=='platform'`
  не запрещает `localStorage` в `platform` — то есть второй store можно завести прямо рядом с
  `SavePort`, и fitness этого не увидит.
- **F3. Поллинг ничем не ограничен.** `setInterval` не проверяется вовсе. Сейчас он один и это
  тикер отображения, но новое «обновление сущностей раз в секунду» пройдёт незамеченным.

## Ожидания

- **N1a. Любая форма импорта из `core` наружу ловится.** Именованный, side-effect, динамический,
  реэкспорт — все четыре дают FAIL, если цель вне `core`.
- **N1b. Второго хранилища нет.** `localStorage`/`sessionStorage` запрещены во всех группах;
  IndexedDB открывается только владельцем `SavePort` и настройками (`teahouse-preferences`, I18).
- **N1c. Поллинг только по одному разрешённому тикеру отображения.** Любой `setInterval` вне
  явного списка валит проверку; текущий список — тикер обратного отсчёта энергии.

## Негативные контроли

- **M1.** `import '../platform/storage.js'` в `core` → FAIL (на доработке проходит — это и есть F1).
- **M2.** `localStorage.setItem` в `platform/storage.ts` → FAIL.
- **M3.** второй `setInterval` в `presentation` → FAIL.

## Границы

- `src/core`, `src/platform` и `src/presentation` в этой работе **не меняются**: контракт
  соблюдён, чинится проверка, а не код.
- I08 (один владелец записи, CAS) закреплён двухтабным сценарием в `tests/e2e.py`; здесь не
  дублируется.
- «publish after save» уже покрыт юнитом `failed persistence never publishes`; отдельного
  правила в fitness не добавляю, чтобы не завести второй владелец того же утверждения.

## Итог

`scripts/fitness.mjs` переписан из однострочника в читаемую проверку; правила те же плюс три
новых. `src/` **не менялся** (`git diff --name-only src/` пусто): контракт соблюдался, чинилась
проверка. `npm run lint` проходит.

### Что добавлено

| Правило | Как проверяется |
|---|---|
| N1a все формы импорта | `SPECIFIER = /(?:from\s+\|import\s*\(\|import\s+)['"]([^'"]+)['"]/g` — именованный, type-only, side-effect, реэкспорт, динамический |
| N1b одно хранилище | `localStorage`/`sessionStorage` запрещены во **всех** группах, включая `platform` |
| N1c нет поллинга сущностей | `setInterval` в `presentation` разрешён только в явном списке; список сверяется с фактом, чтобы не сгнить |

### Негативные контроли (все сработали в отдельном worktree)

| Контроль | Мутация | Результат |
|---|---|---|
| **M1** | `import '../platform/storage.js';` в `src/core/model.ts` | `core/model.ts: core may only import core, got platform` |
| **M2** | `localStorage.setItem(...)` в `src/platform/storage.ts` | `web storage is a second store; the save lives in the SavePort` |
| **M3** | `setInterval(() => {}, 1000)` в `src/presentation/audio.ts` | `setInterval outside the allowed display ticker is per-entity polling` |

M1 — ровно тот случай, который **до** правки проходил молча; он же и был находкой при работе
над NFR-02.

## Что осталось

- I08 (один владелец записи, CAS) держится двухтабным сценарием `tests/e2e.py`, не дублируется.
- «publish after save» держится юнитом `failed persistence never publishes`; второго владельца
  этого утверждения специально не заводил.
- Проверка статическая: она не доказывает отсутствие мутаций, а ловит запрещённые зависимости и
  поллинг. Это записано в выводе самой проверки.
