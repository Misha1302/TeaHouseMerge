# Реестр инвариантов

| ID | Объект/состояние → invariant | Владелец и enforcement | Контрпример / проверка |
|---|---|---|---|
| I01 | Board: одна клетка ≤1 item, unique ID, blocked пуст | core validateState; blocked command precondition | merge в locked, duplicate ID; `core.test.mjs` |
| I02 | move identity, merge consumes exactly 2 produces 1, no other changes | reducer; new ID monotonic | swap mismatched, ghost, max tier; differential oracle 256 pairs |
| I03 | generate atomic: spawn + charge + RNG/deadline or no changes | reducer; full/energy guards | full board consumes energy; stale retry; unit |
| I04 | order multiset distinct, reward once, consumption+reward same transition | reducer ready, orderDone, revision; future unique order IDs | double reward, same cup twice; unit |
| I05 | nonnegative safe integer energy/coins; energy ≤ cap | validateState + checked candidate | overflow, zero energy; unit |
| I06 | deterministic same inputs/seed/clock; no core IO | pure reducer, seed persisted; fitness | replay produces different state; unit differential |
| I07 | rejection returns unchanged snapshot; immutable snapshot | core freeze; no mutation before commit | invalid merge/failed save; unit |
| I08 | publication follows successful transaction; one save owner | Session + SavePort, IndexedDB CAS | 2 tabs overwrite; session mock unit; real two-tab CAS in tests/e2e.py |
| I09 | deadlines absolute; no clock rollback accrual; cap long jumps | reducer + nearest timeout in presentation | exact boundary, rollback, huge forward jump; unit; browser deadline and overdue reload; native resume pending |
| I10 | unknown/corrupt save cannot silently reset | decode + storage transaction | unsupported schema or duplicate IDs; unit decode; browser v0 migration and corrupt IDB protection |
| I11 | UI read-only domain; gesture revision binds to start | readonly/freeze; dispatch only; fitness | stale gesture after tick, animation awards again; core stale check; keyboard cancel/invalid drag in E2E |
| I12 | content refs, weights and chain cycles validated | validateDefinition | missing item, 0 weight, cycle; content tests |
| I13 | commercial assets rights known; no reference binaries | asset registry, review/scan | copied character sprite; release gate PLANNED |
| I14 | production payment/entitlement only from authorized server | future server transaction idempotency | tamper local coins; NOT_RUN, commercial gate |
| I15 | event close/return: no duplicated claims or leaked temporary state | future event policy, explicit reward IDs | claim at deadline twice; PLANNED |

UI observers may fail after commit; cannot report failure of a committed mutation. The session isolates observer exceptions. Production recovery for inaccessible storage and concurrent tabs must not require player to understand revision numbers. Full model invariant coverage is incomplete; fixtures cannot prove unknown original behavior.

В главе garden-2 идентификатор предмета уникален сразу на столе и в кладовой. Перенос между ними сохраняет ID и не меняет RNG, энергию и монеты. Полное хранилище, занятая доска и устаревшая ревизия отклоняются до записи. Лишь предметы на столе подходят для выдачи заказа. Миграция garden-1 добавляет пустую кладовую в том же CAS-хранилище. Последовательность заказов и ремонтов определяет допустимый баланс и открытые клетки; проверяются при декодировании сохранения. Регрессии приведены в `tests/pantry.test.mjs`, `tests/campaign.test.mjs` и браузерном `tests/campaign_e2e.py`.

### Коллекции (garden-3)
Список подтверждённых находок монотонный, состоит только из уникальных ключей контента; создание нового типа при merge/generate фиксируется в той же транзакции. Перенос, хранение, выдача и удаление не отменяют находку. За полную цепочку награда выдаётся явно по ID коллекции; валидатор проверяет eligibility, уникальность claimed IDs и баланс с учётом наград. Повторная команда или reload не начисляет монеты ещё раз. Garden-2 → garden-3 (и garden-1 через garden-2) мигрирует с сохранением ревизии и данных; подтверждает только initial, текущие предметы на столе/в кладовой и требования уже выданных заказов. Прежняя история неизвестна, не реконструируется из предположений о цепочках; в интерфейсе это отдельное состояние history=partial. Миграция не начисляет награду. См. `tests/collection.test.mjs` и E2E. Параметры и награды — самостоятельные, не восстановлены из референса.

### Гости и продолжение (garden-4)
Гость, его имя, портрет и речь заказа — данные контента; валидатор требует уникальные id/имена гостей, ссылку `portrait` вида `file.ext` и существующего гостя у каждого заказа (`campaign guests`, `order guest`, `order dialogue`). Портрет применяется как объявленная ссылка, без особых случаев в CSS. Текущий гость и его реплика выводятся из позиции в списке заказов, поэтому награда, прогресс и баланс не зависят от анимации, FPS или открытых экранов. Гость возвращается с продолжением прошлой просьбы обычным следующим заказом; отдельного скрытого состояния нет. Переход garden-3 → garden-4 добавляет гостей и два заказа и пересчитывает только `orderDone`; board, coins, energy, nextId, rng, progress, pantry и discovery переносятся без изменений, награды не начисляются повторно. Регрессии — `tests/guests.test.mjs` и реальная игра `tests/guest_e2e.py`. Награды и тексты самостоятельные, не восстановлены из референса.
