# Матрица соответствия референсу

Раздельно: источники и факт наблюдения, продуктовое требование, synthetic spike, проверка. Все product parity статусы NOT_RUN — отсутствует версия клиента и реальные контрольные действия. Расхождения не приняты владельцем.

| Observation/source | Эффект игрока | FR/NFR | Исследование | Реализация | Сравнение / расхождение |
|---|---|---|---|---|---|
| O08 S01,S02 | Запуск и возобновление | FR-01 | O08/PROPOSED | Product PLANNED; spike PARTIAL | R01,R08; NOT_RUN; synthetic or absent, difference unapproved |
| O01 S01,S13 | Обучение первому циклу | FR-02 | O01/INFERRED | Product PLANNED; spike PLANNED | R02,R05; NOT_RUN; synthetic or absent, difference unapproved |
| O02 S05, O11 none, O15 S16 | Поле и состояние клеток | FR-03 | O02/O11/SOURCE_BASED+UNKNOWN + O15/OBSERVED (video only) | Product PLANNED; spike PARTIAL | R02,R08, R02,R03,R05,R06; NOT_RUN; synthetic or absent, difference unapproved |
| O01 S01,S13, O11 none | Объединение предметов | FR-04 | O01/O11/SOURCE_BASED+UNKNOWN | Product PLANNED; spike PARTIAL | R02,R05, R02,R03,R05,R06; NOT_RUN; synthetic or absent, difference unapproved |
| O09 S09,S10,S12, O11 none | Перенос, отмена и lock/unlock | FR-05 | O09/O11/UNKNOWN | Product PLANNED; spike PARTIAL | R03,R04,R06, R02,R03,R05,R06; NOT_RUN; synthetic or absent, difference unapproved |
| O11 none | Генераторы и RNG | FR-06 | O11/UNKNOWN | Product PLANNED; spike PARTIAL | R02,R03,R05,R06; NOT_RUN; synthetic or absent, difference unapproved |
| O09 S09,S10,S12, O11 none | Цепочки и special items | FR-07 | O09/O11/UNKNOWN | Product PLANNED; spike PLANNED | R03,R04,R06, R02,R03,R05,R06; NOT_RUN; synthetic or absent, difference unapproved |
| O09 S09,S10,S12, O11 none | Инвентарь, удаление и переполнение | FR-08 | O09/O11/UNKNOWN | Product PLANNED; spike PLANNED | R03,R04,R06, R02,R03,R05,R06; NOT_RUN; synthetic or absent, difference unapproved |
| O01 S01,S13, O02 S05, O15/O16 S16 | Заказы: представление и eligibility | FR-09 | O01/O02/SOURCE_BASED + O15/O16/OBSERVED (video only; rules unknown) | Product PLANNED; spike PARTIAL | R02,R05, R02,R08; NOT_RUN; synthetic or absent, difference unapproved |
| O01 S01,S13, O16 S16 | Выдача заказа | FR-10 | O01/SOURCE_BASED + O16/OBSERVED (video feedback only) | Product PLANNED; spike PARTIAL | R02,R05; NOT_RUN; synthetic or absent, difference unapproved |
| O11 none | Обновление и выбор заказов | FR-11 | O11/UNKNOWN | Product PLANNED; spike PLANNED | R02,R03,R05,R06; NOT_RUN; synthetic or absent, difference unapproved |
| O02 S05, O09 S09,S10,S12 | Энергия, заряд и дедлайны | FR-12 | O02/O09/OBSERVED+UNKNOWN | Product PLANNED; spike PARTIAL | R02,R08, R03,R04,R06; NOT_RUN; synthetic or absent, difference unapproved |
| O01 S01,S13, O02 S05 | Валюты и баланс | FR-13 | O02/O01/OBSERVED+SOURCE_BASED | Product PLANNED; spike PARTIAL | R02,R05, R02,R08; NOT_RUN; synthetic or absent, difference unapproved |
| O05 S03, O07 S02,S11 | Коллекции и discovery | FR-14 | O05/O07/SOURCE_BASED | Product PLANNED; spike PLANNED | R06,R07; NOT_RUN; synthetic or absent, difference unapproved |
| O01 S01,S13, O02 S05 | Уровни, XP и unlocks | FR-15 | O01/O02/SOURCE_BASED | Product PLANNED; spike PLANNED | R02,R05, R02,R08; NOT_RUN; synthetic or absent, difference unapproved |
| O09 S09,S10,S12, O12 S02,S09 | Темп прогрессии и цели | FR-16 | O09/O12/UNKNOWN | Product PLANNED; spike PLANNED | R03,R04,R06, R08; NOT_RUN; synthetic or absent, difference unapproved |
| O01 S01,S13, O03 S01,S06 | Восстановление чайной | FR-17 | O03/O01/SOURCE_BASED | Product PLANNED; spike PLANNED | R02,R05, R07,R08; NOT_RUN; synthetic or absent, difference unapproved |
| O03 S01,S06, O06 S04, O14 S15 | Декорации и камера | FR-18 | O03/O06/SOURCE_BASED+OBSERVED + O14/OBSERVED (video only) | Product PLANNED; spike PLANNED | R07,R08, R06,R07; NOT_RUN; synthetic or absent, difference unapproved |
| O04 S01,S02, O13 S15 | Сюжетные главы и диалоги | FR-19 | O04/SOURCE_BASED + O13/OBSERVED (video only) | Product PLANNED; spike PLANNED | R07; NOT_RUN; synthetic or absent, difference unapproved |
| O04 S01,S02, O09 S09,S10,S12 | Персонажи, отношения и выбор | FR-20 | O04/O09/INFERRED | Product PLANNED; spike PLANNED | R07, R03,R04,R06; NOT_RUN; synthetic or absent, difference unapproved |
| O05 S03 | События: отдельное поле | FR-21 | O05/SOURCE_BASED | Product PLANNED; spike PLANNED | R06,R07; NOT_RUN; synthetic or absent, difference unapproved |
| O06 S04, O07 S02,S11 | События: очки, обмен, карты | FR-22 | O06/O07/SOURCE_BASED | Product PLANNED; spike PLANNED | R06,R07; NOT_RUN; synthetic or absent, difference unapproved |
| O07 S02,S11, O09 S09,S10,S12 | События: календарь и ежедневные/соревновательные механики | FR-23 | O07/O09/UNKNOWN | Product PLANNED; spike PLANNED | R06,R07, R03,R04,R06; NOT_RUN; synthetic or absent, difference unapproved |
| O08 S01,S02 | Сохранение, reload, восстановление | FR-24 | O08/PROPOSED | Product PLANNED; spike PARTIAL | R01,R08; NOT_RUN; synthetic or absent, difference unapproved |
| O08 S01,S02 | Офлайн и прерывания | FR-25 | O08/UNKNOWN+PROPOSED | Product PLANNED; spike PLANNED | R01,R08; NOT_RUN; synthetic or absent, difference unapproved |
| O10 S01,S02,S05,S06 | Настройки, звук, доступность | FR-26 | O10/PROPOSED | Product PLANNED; spike PARTIAL | R08; NOT_RUN; synthetic or absent, difference unapproved |
| O08 S01,S02 | Поддержка и приватность | FR-27 | O08/PROPOSED | Product PLANNED; spike PLANNED | R01,R08; NOT_RUN; synthetic or absent, difference unapproved |
| O08 S01,S02 | Аккаунт и синхронизация (условно) | FR-28 | O08/UNKNOWN | Product PLANNED; spike PLANNED | R01,R08; NOT_RUN; synthetic or absent, difference unapproved |
| O08 S01,S02 | Магазин и покупки (условно) | FR-29 | O08/SOURCE_BASED | Product PLANNED; spike PLANNED | R01,R08; NOT_RUN; synthetic or absent, difference unapproved |
| O08 S01,S02 | Реклама и награды (условно) | FR-30 | O08/SOURCE_BASED | Product PLANNED; spike PLANNED | R01,R08; NOT_RUN; synthetic or absent, difference unapproved |
| O12 S02,S09 | Локализация и контентные версии | FR-31 | O12/SOURCE_BASED | Product PARTIAL; spike PARTIAL | RU/EN через ключи, EN — авторская таблица; плюрализация 1/2/5, fallback на RU, язык в настройках вне прогресса проверены unit и реальной игрой; обзор носителем NOT_RUN; другие языки не заявлены |
| O10 S01,S02,S05,S06 | Арт, анимация и аудио | FR-32 | O10/OBSERVED+SOURCE_BASED | Product PLANNED; spike PARTIAL | R08; NOT_RUN; synthetic or absent, difference unapproved |
| PROPOSED (not reference claim) | Инструменты контентного производства | FR-33 | PROPOSED | Product PLANNED; spike PARTIAL | owner acceptance; NOT_RUN; synthetic or absent, difference unapproved |
| PROPOSED (not reference claim) | Мобильная упаковка | FR-34 | PROPOSED | Product PLANNED; spike PLANNED | owner acceptance; NOT_RUN; synthetic or absent, difference unapproved |
| O04 S01,S02, PF-02 (player feedback) | Новые клиенты с собственными заданиями | FR-35 | O04/PROPOSED | Product PARTIAL; spike PARTIAL | Игровая часть пройдена browser E2E; растровые портреты и приёмка владельца открыты |
