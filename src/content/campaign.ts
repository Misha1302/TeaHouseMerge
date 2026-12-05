import type { Definition, Order } from '../core/model.js';

// An original short campaign, independently authored; not reference parameters.
const orders = [
    { id: 'welcome', guest: 'Мэй', title: 'Чай для Мэй', needs: ['cup'], reward: 12 },
    { id: 'breakfast', guest: 'Хан', title: 'Тёплый завтрак', needs: ['bun'], reward: 18 },
    { id: 'quiet-hour', guest: 'Мэй', title: 'Чайная пауза', needs: ['pot', 'dough'], reward: 24 },
    { id: 'visitors', guest: 'Линь', title: 'Встреча друзей', needs: ['tea-tray', 'pastry'], reward: 36 },
    { id: 'celebrate', guest: 'Хан', title: 'Праздник у окна', needs: ['tea-set', 'cake'], reward: 60 },
    { id: 'farewell', guest: 'Линь', title: 'Последний чай на сегодня', needs: ['cup', 'bun'], reward: 20 },
] as const satisfies readonly Order[];
export const campaign = {
    version: 'garden-3', cols: 6, rows: 6, blocked: [29, 34, 35],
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
        repairs: [
            { title: 'Прибраться у окна', room: 'Старая чайная', cost: 12, afterOrders: 1, unlock: [29], dialogue: ['Мэй: Теперь здесь совсем другой свет!', 'Мэй: Давай приготовим что-нибудь к чаю.'] },
            { title: 'Обновить чайный зал', room: 'Светлая чайная', cost: 36, afterOrders: 3, unlock: [34], dialogue: ['Хан: Я давно не видел чайную такой уютной.', 'Мэй: Пусть сюда приходят за теплом и тишиной.'] },
            { title: 'Открыть чайный сад', room: 'Чайная и сад', cost: 60, afterOrders: 5, unlock: [35], dialogue: ['Линь: Аромат чая долетает до самого сада.', 'Мэй: Мы открыты! Спасибо, что вернули этот дом к жизни.'] },
        ],
    },
} as const satisfies Definition;
