# Риски, неизвестные и adversarial review

| ID | Риск / альтернативное объяснение | Влияние | Cheapest discriminator / владелец / exit |
|---|---|---|---|
| K01 | Перепутать Journey или версию/cohort; маркетинг не совпадает с live | весь parity неверен | R01, research; identity + screen/level matrix; OPEN |
| K02 | Скрытая RNG зависит от заказов, уровня, pity, сессии, а не fixed weights | экономика, темп | R03, economy; stratified holdout + CI; OPEN |
| K03 | Неизвестные late game и event/content scope; слишком рано оценить объём | product completeness | R05–R07, product; catalog + owner-approved target snapshot; OPEN |
| K04 | Насыщенная room ломает DOM, WebGL context loss/WebView | выбор renderer | 33f47f5: desktop native WebGL loss/restore and pixel checks pass; target WebView/device open |
| K05 | CAS/persistence actual IDB failure or eviction | потеря прогресса | браузер E2E + kill/background/quota device; platform; desktop browser tests available; eviction and power loss open |
| K06 | Stale drag/selection consumes wrong item; frame loop duplicates state | массовые ошибки | expected revision, immutable snapshot + one session; test races; desktop CAS and input tests available |
| K07 | Clock manipulated or jump forward | платная экономика | client-only trust not sufficient; server policy and threat model before shop; OPEN |
| K08 | Сложная контентная модель заставляет Codex редактировать dozens files | стоимость производства | add chain+room variant data-only, count touched code files; content; OPEN |
| K09 | Копирование IP / неизвестные права | release blocker | rights manifest + independent review; art owner; OPEN |
| K10 | Local build not remote CI; local tools installed globally | reproducibility | clean extraction, locked compiler, `npm ci`, CI with pinned Ubuntu; engineering; partial |
| K11 | Local Chromium administrator policy denies HTTP | visual/E2E | localhost verified on 8979a12 in system Chromium 158; original environment policy scoped to that host |
| K12 | Prototype design unlike original due to placeholder assets | UX parity | R08 and own approved art pack; product/art; OPEN |
| K13 | User-visible error after saved commit if observer throws | duplicate retry risk | isolate presentation callbacks after commit; tested session; repair implemented |
| K14 | One timer fires while save busy or before exact deadline | no future recovery | reschedule on tick no-change/busy; unit boundary + Chromium UI/IDB deadline and overdue reload; native sleep pending |
| K15 | False readiness from synthetic fixtures or self-review | bad release decision | separate spike, reference parity, user acceptance, external signature; project owner; OPEN |

## Adversarial review changes

1. Rejected two independent authoritative UI stores; state immutable, one session. Input commands carry revision to reject stale gesture, keyboard selection also captures revision. Renderer does not award on animation end.
2. Replaced optimistic publish with compare-and-set durable commit. Fixed listener failure not converting successful storage into failure; browser storage tests exercise real IDB. Failure after corrupted save must not overwrite progress; decode tests cover invalid fields, not every corruption mode.
3. Deadline arithmetic rather than per-item polling. Explicit deterministic clock/RNG; reschedule after an early/busy tick. Cap offline gains; not an anti-cheat claim.
4. Kept single modular app; no service, queue, multiple databases. Engine decision explicitly provisional, dependency-free fallback is a test instrument, not architecture approval.
5. Reference sources are promotions, store descriptions, user reports, tracker. No exact chain/cost, pixel parity or total coverage asserted. Scope discovery is a release dependency, not optional post-MVP polish.
6. No independent reviewer was run; same-agent critique plus independent *mechanism* (node assertions/differential oracle and compiler) is not independent organizational review. All future release requires separately approved acceptance contract, exact SHA, external evidence, and rights review. CompilationLab claim_gate/preclaim NOT_RUN, no signed external receipts. No deployment claim.
