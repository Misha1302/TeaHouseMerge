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

Android-снимки берутся с дисплея через ADB: системная строка и видимые уведомления могут попасть в локальный PNG. Перед запуском уберите личные данные с экрана. Отчёт проверяет наличие цветов предметов на каждом сохранённом снимке. Проверьте сами снимки, результаты и сопоставимость условий перед выводом. PASS означает полный собранный workload, а не выполнение latency/performance бюджета или принятие ADR. С флагом `--input-actions 60` после комнаты каждый адаптер получает одну и ту же серию из 60 переносов. CDP вводит touch-события в новую вкладку на уникальном loopback-origin с отдельным IndexedDB. Проверяются pointer-события, опубликованная и сохранённая ревизии после каждого переноса, а также reload. Распределения измеряют время от получения pointerup до обновления DOM и до второго requestAnimationFrame после обновления. Аппаратная задержка сенсора и время физического вывода остаются открытыми.

## Диагностический запуск без физического телефона

`--serial EMULATOR_SERIAL --emulator-smoke` использует Android emulator для проверки ADB/CDP пути, только 2 секунды вместо 120. `--desktop-cdp-smoke http://127.0.0.1:9222` проверяет измеритель на локальном Chromium с открытым CDP портом. Оба режима явно записывают физический gate NOT_RUN и не дают мобильного performance evidence. Не передавайте этот CDP порт во внешнюю сеть.

## Сцена в Android System WebView

В `experiments/android-webview` находится отдельный Android-хост для P0c. Он упаковывает результат штатной команды `npm run build` и по умолчанию открывает кампанию из `index.html`, а с явным параметром renderer — поле или комнату из `renderer.html`. Каждый адаптер получает собственный HTTPS-origin и IndexedDB. Ресурсы обслуживаются из APK, разрешение на интернет приложению не требуется.

Из корня репозитория с JDK 17, Gradle 8.13 и Android SDK Platform 35:

```sh
git rev-parse HEAD
npm ci
gradle -p experiments/android-webview assembleDebug
```

Команды для отдельного тестового устройства:

```sh
adb -s "$SERIAL" install -r experiments/android-webview/build/outputs/apk/debug/*-debug.apk
adb -s "$SERIAL" shell am start -S -n org.teahouse.rendererprobe/.RendererActivity --es renderer phaser --es mode room
adb -s "$SERIAL" shell dumpsys webviewupdate
```

Допустимые значения `renderer` — `dom`, `phaser`, `pixi`. Режимы — `board` и `room`. Запуск из меню открывает кампанию, на отдельном постоянном HTTPS-origin `campaign.renderer.invalid`. Повторный запуск через ADB перезапускает процесс хоста и сохраняет IndexedDB. Для сравнения фиксируйте Git SHA сборки, SHA-256 APK и фактическую версию провайдера WebView. В debug-сборке страница доступна через Chrome DevTools по USB.

Для автоматической серии установите дополнительную зависимость Python `websocket-client==1.9.0`. Соберите и установите debug APK с чистой ревизии. Для эмулятора запустите:

```sh
python3 scripts/renderer_webview.py --serial "$SERIAL" --emulator-smoke
```

На согласованном физическом устройстве укажите `--physical --conditions '...'` вместо `--emulator-smoke`. Протокол включает по 60 переносов и по 120 секунд комнаты для каждого адаптера (2 секунды в диагностике эмулятора). Опция `--repetitions 3` смещает порядок для каждого повтора комнаты. Измеритель перезапускает только процесс тестового приложения, подключается к его странице через временный ADB forward и использует отдельный HTTPS-origin на серию. После перезагрузки поля проверяет IndexedDB в том же origin. Для независимой сверки сохранённых снимков, сырых выборок и сводок выполните:

```sh
python3 scripts/renderer_webview.py --verify evidence/renderer-webview/<timestamp>/receipt.json
```

Квитанция сохраняет Git SHA, хеш установленного APK, хеши упакованных ресурсов в сравнении со свежей локальной сборкой, сведения о WebView и условия устройства. Снимки комнаты содержат видимую поверхность дисплея. Аппаратные измерения остаются открытыми.


## Offline campaign smoke (Android emulator)

Для нового изолированного AVD, без пользовательских сохранений, после чистой сборки и установки APK:

```sh
adb -s "$SERIAL" shell cmd connectivity airplane-mode enable
adb -s "$SERIAL" shell svc wifi disable
adb -s "$SERIAL" shell svc data disable
adb -s "$SERIAL" shell am force-stop org.teahouse.rendererprobe
python scripts/campaign_android.py --serial "$SERIAL" --out evidence/campaign-android/<timestamp>
```

Проверяет normal launcher без renderer extras, офлайн-загрузку, merge (touch), первый заказ и ремонт, фактический IndexedDB до и после Android force-stop, повторный запуск с тем же origin, PNG с дисплея. Измерение запуска до наблюдаемой доступности поля (включая ADB/CDP overhead) и пятисекундная выборка rAF комнаты диагностические; не заменяют физический Android/iOS gate. Выполнять только на свежем эмуляторе. Квитанция сверяет SHA установленного APK и упакованные ресурсы с чистой ревизией.
