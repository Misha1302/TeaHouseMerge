# ADR-001 — Presentation renderer (PROVISIONAL)

All three adapters share the synthetic 4×4 fixture, immutable Session snapshot, IndexedDB transactions and accessible React input/HUD. The DOM adapter positions images. Phaser and PixiJS render the same artwork into WebGL canvases. Only the presentation layer imports the renderer libraries. The fallback at `/` remains available for the independent browser suite.

Run `python3 scripts/renderer_benchmark.py --seconds 120` after `npm ci` and Playwright setup. Each renderer receives the same invalid/valid drop, generation, order and reload sequence. The room has 200 sprites, 20 animated, plus 10 overlays. Record browser/backend, hardware, rAF intervals, source SHA, and screenshots. See `02_ARCHITECTURE.md` for decision criteria.

Phaser remains the provisional candidate for scene/camera/tween lifecycle. An Android/iOS device comparison with the same workload, context restoration, input reliability and real room content remains open. Production selection and mass asset production require those results.

## Браузерный эксперимент на c1d4de3

Проверена ревизия `c1d4de391ccb254e8a2026702a17dd0353d5afe7`. На четырёх viewport (360×800, 390×844, 430×932 и 768×1024) все три адаптера сохранили идентичные начальный, объединённый и восстановленный snapshots. Неверная пара сохранила состояние, из двух листьев получилась чашка с новым ID. Генератор списал единицу энергии, заказ начислил 12 монет. Это значения синтетического fixture.

Комната 390×844, DPR 1, 200 предметов, из них 20 двигаются, ещё 10 оверлеев. На адаптер — 5 с прогрева и один непрерывный замер 120 с. Порядок DOM → Phaser → PixiJS, отдельный browser context для каждого. Fedora x86_64, Intel Core i9-13900HK, Chromium 143.0.7499.4 headless, WebGL через ANGLE SwiftShader. Интервал измерялся между вызовами requestAnimationFrame в основном потоке.

| Адаптер сцены | Интервалов | p50, мс | p95, мс | p99, мс | Интервалов >25 мс |
|---|---:|---:|---:|---:|---:|
| dom | 6837 | 16.7 | 16.8 | 33.4 | 156 |
| phaser | 3098 | 33.4 | 66.7 | 100.0 | 2595 |
| pixi | 4029 | 33.3 | 50.1 | 66.7 | 2402 |

На общем хосте фоновая нагрузка менялась. Сразу после серии Linux load average за 1/5/15 мин составил 46.39/30.14/19.35 при 20 логических CPU. По одной последовательной серии нельзя отделить эффект движка от порядка и нагрузки. Замер описывает эти адаптеры и программный WebGL на данном хосте. Сырые интервалы, длительности, одиночные замеры от pointerup до обновления HUD и хеши артефактов сохранены по ревизии. Частота вывода кадров дисплеем, энергопотребление, поведение мобильного GPU и восстановление WebGL после потери контекста требуют проверки на целевых устройствах. Короткий CI-прогон проверяет работоспособность сценариев. [Данные](../measurements/c1d4de3/desktop.json) · [Интервалы rAF](../measurements/c1d4de3/room-intervals-ms.json.gz) · [Прогон CI и снимки](https://github.com/Misha1302/TeaHouseMerge/actions/runs/47425502901).

## Восстановление контекста на 33f47f5

На статическом поле Phaser после события восстановления контекста изображения предметов исчезали до следующего действия. Адаптеры Phaser и PixiJS теперь повторно рисуют последнюю проекцию сцены при восстановлении. Состояние игры по-прежнему публикует Session после транзакции IndexedDB.

Chromium 143 потерял и восстановил настоящий WebGL-контекст каждого адаптера через `WEBGL_lose_context`. Первое восстановление вернуло оба листа без ввода. После слияния в целевой клетке видна чашка. При второй потере контекста генерация и выдача заказа завершились, а после восстановления и reload пиксели и запись IndexedDB соответствовали ревизии игры 3. Снимки шести состояний каждого адаптера сохранены в CI. На одном предварительном локальном прогоне перезагрузка Phaser превысила 30 с; причина не установлена. Повторные локальные прогоны и чистый CI прошли. Проверка системной выгрузки WebView остаётся открытой. [Запуск и снимки](https://github.com/Misha1302/TeaHouseMerge/actions/runs/47430711486).
