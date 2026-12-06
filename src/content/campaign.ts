import type { Definition, Order } from '../core/model.js';

// An original short campaign, independently authored; not reference parameters.
// Every guest has their own reason to visit, manner of speech and request. The last
// order returns Yùn with a continuation of her earlier request.
const guests = [
    { id: 'may', name: 'Мэй', portrait: 'host.webp' },
    { id: 'han', name: 'Хан', portrait: 'han.webp' },
    { id: 'lin', name: 'Линь', portrait: 'lin.webp' },
    { id: 'yun', name: 'Юнь', portrait: 'yun.svg' },
    { id: 'bo', name: 'Бо', portrait: 'bo.svg' },
] as const;
const orders = [
    { id: 'welcome', guest: 'Мэй', title: 'Чай для Мэй', needs: ['cup'], reward: 12, xp: 12,
      speech: 'Я вернулась в этот дом после долгой дороги. Можно мне просто чашку чая?',
      reply: 'Тот самый вкус. Теперь я дома.' },
    { id: 'breakfast', guest: 'Хан', title: 'Тёплый завтрак', needs: ['bun'], reward: 18, xp: 18,
      speech: 'Печь в мастерской потухла, а работа ждёт. Не найдётся ли чего-нибудь к чаю?',
      reply: 'Вот это завтрак! Пойду лепить горшки сытым.' },
    { id: 'quiet-hour', guest: 'Мэй', title: 'Чайная пауза', needs: ['pot', 'dough'], reward: 24, xp: 24,
      speech: 'Хочу накрыть стол для двух старых друзей. Нужен чайник и что-нибудь мягкое.',
      reply: 'Пусть этот час будет тихим.' },
    { id: 'visitors', guest: 'Линь', title: 'Встреча друзей', needs: ['tea-tray', 'pastry'], reward: 36, xp: 36,
      speech: 'С поля пришли соседи. Им бы поднос с чаем и сладкое к разговору.',
      reply: 'Соседи довольны. Спасибо, что не прогнали.' },
    { id: 'celebrate', guest: 'Хан', title: 'Праздник у окна', needs: ['tea-set', 'cake'], reward: 60, xp: 60,
      speech: 'Мастерская закончила большой заказ. Накроем стол у окна, как в старые годы?',
      reply: 'Такого праздника здесь не было много лет.' },
    { id: 'farewell', guest: 'Линь', title: 'Последний чай на сегодня', needs: ['cup', 'bun'], reward: 20, xp: 20,
      speech: 'Уже темнеет, а мне ещё возвращаться. Дай что-нибудь в дорогу.',
      reply: 'С этим дойду до самого дома.' },
    { id: 'herbs', guest: 'Юнь', title: 'Настой для путников', needs: ['cup', 'dough'], reward: 28, xp: 28,
      speech: 'Я пришла из деревни за рекой. Дорога выстудила — нужен горячий чай и что-нибудь мягкое.',
      reply: 'Вот теперь я согрелась. Я вернусь с ответной просьбой.' },
    { id: 'boat-crew', guest: 'Бо', title: 'Партия для лодочников', needs: ['bun', 'tea-tray'], reward: 46, xp: 46,
      speech: 'Команда ждёт на пристани, а отходить скоро. Соберите партию, чтобы не ушли голодными.',
      reply: 'Вся команда сыта. Держите, заработали.' },
    { id: 'promised', guest: 'Юнь', title: 'Обещанный сбор', needs: ['pot', 'pastry'], reward: 54, xp: 54,
      speech: 'Как обещала, я вернулась: деревня собирается на праздник. Нужен большой чайник и угощение.',
      reply: 'Праздник состоится. Это и ваша заслуга.' },
] as const satisfies readonly Order[];
export const campaign = {
    version: 'garden-5', cols: 6, rows: 6, blocked: [29, 34, 35],
    items: {
        leaf: { title: 'Чайный лист', next: 'cup' },
        cup: { title: 'Чашка чая', next: 'pot' },
        pot: { title: 'Чайник', next: 'tea-tray' },
        'tea-tray': { title: 'Чайный поднос', next: 'tea-set' },
        'tea-set': { title: 'Чайный сервиз', next: null },
        flour: { title: 'Мука', next: 'dough' },
        dough: { title: 'Тесто', next: 'bun' },
        bun: { title: 'Булочка', next: 'pastry' },
        pastry: { title: 'Пирожное', next: 'cake' },
        cake: { title: 'Торт', next: null },
    },
    generator: { cost: 1, outputs: [{ kind: 'leaf', weight: 3 }, { kind: 'cup', weight: 1 }] },
    economy: { cap: 60, interval: 30000 },
    order: orders[0],
    initial: [
        'leaf', 'leaf', 'pot', null, null, null,
        null, 'flour', 'flour', 'dough', null, null,
        null, null, 'leaf', null, 'bun', null,
        null, null, null, null, null, null,
        null, null, null, null, null, null,
        null, null, null, null, null, null,
    ],
    campaign: {
        orders,
        guests,
        pantrySlots: 6,
        decorations: {
            afterRepair: 2,
            options: [
                { id: 'vase', title: 'Цветочная ваза' },
                { id: 'bonsai', title: 'Миниатюрный бонсай' },
                { id: 'crane', title: 'Золотистый журавль' },
            ],
            // Percentages in 800×1200 source artwork; y is the tabletop contact point.
            anchors: [
                { stage: 2, x: 24, y: 74, width: 22 },
                { stage: 3, x: 11, y: 71, width: 19 },
            ],
        },
        collections: [
            { id:'tea-chain', title:'Чайная коллекция', root:'leaf', reward:10 },
            { id:'bakery-chain', title:'Коллекция выпечки', root:'flour', reward:10 },
        ],
        secondary: { cost: 1, outputs: [{ kind: 'flour', weight: 3 }, { kind: 'dough', weight: 1 }] },
        // AUTHOR_DECISION. Merge Teahouse thresholds and reward values are not confirmed
        // (R02/R05/R06 open). XP equals the order's coin reward plus a per-repair value;
        // the whole authored chapter yields 418 XP. Unlocks are optional explanations only,
        // never gates, so a migrated or finished save cannot become unplayable.
        progression: {
            levels: [
                { xp: 0, title: 'Ученик', unlocks: [] },
                { xp: 30, title: 'Помощник', unlocks: ['recipe-hint'] },
                { xp: 150, title: 'Мастер чая', unlocks: ['album-hints'] },
                { xp: 400, title: 'Хранитель сада', unlocks: ['guest-preview'] },
            ],
            unlocks: [
                { id: 'recipe-hint', title: 'Подсказка рецепта' },
                { id: 'album-hints', title: 'Названия в альбоме' },
                { id: 'guest-preview', title: 'Следующий гость' },
            ],
        },
        repairs: [
            { title: 'Прибраться у окна', room: 'Старая чайная', cost: 12, xp: 20, afterOrders: 1, unlock: [29], dialogue: ['Мэй: Теперь здесь совсем другой свет!', 'Мэй: Давай приготовим что-нибудь к чаю.'] },
            { title: 'Обновить чайный зал', room: 'Светлая чайная', cost: 36, xp: 40, afterOrders: 3, unlock: [34], dialogue: ['Хан: Я давно не видел чайную такой уютной.', 'Мэй: Пусть сюда приходят за теплом и тишиной.'] },
            { title: 'Открыть чайный сад', room: 'Чайная и сад', cost: 60, xp: 60, afterOrders: 5, unlock: [35], dialogue: ['Линь: Аромат чая долетает до самого сада.', 'Мэй: Мы открыты! Спасибо, что вернули этот дом к жизни.'] },
        ],
    },
} as const satisfies Definition;
