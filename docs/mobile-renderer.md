# P0c: локальный Android Chrome room benchmark

Это сравнение одного синтетического workload (200 sprites, 20 animated, 10 overlays), не подтверждение production или WebView. Используется тот же измеритель rAF, что в desktop harness, без смены viewport, DPR, touch, refresh rate или user agent. rAF не является аппаратным timestamp показа кадров.

## Подготовка

1. Выберите согласованный физический телефон Android; запишите модель, OS и режим частоты дисплея. Установите Chrome и завершите onboarding. Подключите по USB к доверенному компьютеру, включите USB debugging и подтвердите доступ ADB. Не используйте чужое устройство.
2. На телефоне откройте Chrome, оставьте его активным в портретной ориентации, включите достаточное время ожидания экрана. Закройте фоновые тяжёлые задачи; зафиксируйте питание, заряд/температуру, режим охлаждения и яркость. Не трогайте экран во время замеров; не запускайте DevTools screencast.
3. На хосте используйте pinned Node, `npm ci`, Python 3.11+, `python -m pip install playwright==1.57.0 Pillow==12.3.0`, Android platform-tools в PATH. Проверьте `adb devices -l`. Не требуется локальная копия Chromium для этого runner.

```sh
python scripts/renderer_mobile.py --serial DEVICE_SERIAL --physical \
  --conditions 'portrait; 60 Hz selected; fixed brightness; no background tasks; USB power'
```

Runner строит dist, хеширует неизменный временный снимок, запускает loopback server и соединяет его с localhost телефона через ADB reverse. CDP tunnel привязан к Chrome на этом же устройстве. Создаётся и закрывается только отдельная вкладка для каждого адаптера; остальные вкладки и профиль не очищаются. Reverse/forward mappings удаляются после завершения. Приложение не публикуется.

Каждый адаптер получает 5 секунд прогрева + 120 секунд выборки; порядок DOM/Phaser/Pixi; `--repetitions 3` циклически смещает порядок. Для сравнения используйте одно устройство и сопоставимые условия. Смена видимости/геометрии во время замера делает прогон невалидным.

Отчёт: `evidence/renderer-mobile/<timestamp>/receipt.json` содержит source HEAD/status/digest (до и после), build hashes, подтверждение физического устройства оператором, браузер/CDP, hardware/OS, viewport/DPR, условия, снимки до/после и отдельные JSON-массивы сырых интервалов по адаптеру. Thermal/battery diagnostics до и после каждого замера — наблюдения, не инструментальная оценка расхода энергии. Для проверки receipt:

```sh
python scripts/renderer_mobile.py --verify evidence/renderer-mobile/<timestamp>/receipt.json
```

Android-снимки берутся с дисплея через ADB: системная строка и видимые уведомления могут попасть в локальный PNG. Перед запуском уберите личные данные с экрана. Отчёт проверяет наличие цветов предметов на каждом сохранённом снимке. Проверьте сами снимки, результаты и сопоставимость условий перед выводом. PASS означает полный собранный workload, а не выполнение latency/performance бюджета или принятие ADR. Board touch, latency 50+ действий, WebView, context recovery и iOS остаются отдельными экспериментами.

## Диагностический запуск без физического телефона

`--serial EMULATOR_SERIAL --emulator-smoke` использует Android emulator для проверки ADB/CDP пути, только 2 секунды вместо 120. `--desktop-cdp-smoke http://127.0.0.1:9222` проверяет измеритель на локальном Chromium с открытым CDP портом. Оба режима явно записывают физический gate NOT_RUN и не дают мобильного performance evidence. Не передавайте этот CDP порт во внешнюю сеть.
