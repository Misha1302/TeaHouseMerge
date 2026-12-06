import { test } from 'node:test';
import assert from 'node:assert/strict';
import { campaign } from '../dist/content/campaign.js';
import {
    content, missingKeys, orphanKeys, pluralCategory, plural, translate,
    itemKey, orderTitleKey, orderSpeechKey, orderReplyKey, guestNameKey, repairTitleKey,
    repairRoomKey, repairDialogueKey, collectionKey, decorKey, levelKey, unlockKey,
    dialogueSpeaker,
} from '../dist/content/locales.js';
import { ui } from '../dist/presentation/locales.js';
import { catalogs, createTranslator, untranslatedKeys } from '../dist/presentation/i18n.js';

const t = createTranslator('ru');
const en = createTranslator('en');

// The interface and the authored content share one namespace in the translator, so a
// clash would hide a string. The prefixes are disjoint by construction.
test('interface and content key prefixes cannot shadow each other', () => {
    const overlap = Object.keys(ui.ru).filter(key => Object.hasOwn(content.ru, key));
    assert.deepEqual(overlap, []);
    // Russian has three plural forms and English two, so `*.few` exists only in Russian;
    // every other interface key is present in both languages.
    const ruKeys = Object.keys(ui.ru).filter(key => !key.endsWith('.few')).sort();
    assert.deepEqual(ruKeys, Object.keys(ui.en).sort());
    for (const key of ruKeys) assert.ok(!key.endsWith('.few'));
});

// Every Russian content string the game can show has a key, derived from the data itself.
test('every authored content string has a Russian key', () => {
    const expected = [];
    for (const [kind, item] of Object.entries(campaign.items)) expected.push([itemKey(kind), item.title]);
    for (const guest of campaign.campaign.guests) expected.push([guestNameKey(guest.id), guest.name]);
    for (const order of campaign.campaign.orders) {
        expected.push([orderTitleKey(order.id), order.title]);
        expected.push([orderSpeechKey(order.id), order.speech]);
        expected.push([orderReplyKey(order.id), order.reply]);
    }
    campaign.campaign.repairs.forEach((repair, index) => {
        expected.push([repairTitleKey(index), repair.title]);
        expected.push([repairRoomKey(index), repair.room]);
        repair.dialogue.forEach((text, line) => expected.push([repairDialogueKey(index, line), text]));
    });
    for (const collection of campaign.campaign.collections) expected.push([collectionKey(collection.id), collection.title]);
    for (const decor of campaign.campaign.decorations.options) expected.push([decorKey(decor.id), decor.title]);
    campaign.campaign.progression.levels.forEach((level, index) => expected.push([levelKey(index + 1), level.title]));
    for (const unlock of campaign.campaign.progression.unlocks) expected.push([unlockKey(unlock.id), unlock.title]);
    for (const [key, value] of expected) assert.equal(content.ru[key], value, key);
});

test('no English key is missing or empty, and no English key is invented', () => {
    assert.deepEqual(missingKeys(catalogs, 'en'), []);
    assert.deepEqual(untranslatedKeys(), []);
    assert.deepEqual(orphanKeys(catalogs, 'en'), []);
    for (const [key, value] of Object.entries(content.en)) assert.ok(value.trim(), key);
    for (const [key, value] of Object.entries(ui.en)) assert.ok(value.trim(), key);
});

// Fallback is a real path, not a theoretical one: the English catalog is asked for a key it
// does not have, and the Russian string comes back instead of `undefined` or the key.
test('a key missing in the chosen locale falls back to Russian and never to undefined', () => {
    const without = { ru: { 'x.y': 'Русский текст' }, en: {} };
    assert.equal(translate(without, 'en', 'x.y'), 'Русский текст');
    assert.equal(translate(without, 'en', 'not.there'), '');
    assert.notEqual(translate(without, 'en', 'not.there'), 'not.there');
    assert.equal(translate(without, 'ru', 'x.y'), 'Русский текст');
});

test('placeholders are filled; an unknown placeholder is left intact, not blanked', () => {
    assert.equal(t.t('ui.level', { n: 3 }), 'Уровень 3');
    assert.equal(en.t('ui.level', { n: 3 }), 'Level 3');
    assert.equal(t.t('ui.serve', { n: 12 }), 'Выдать · +12');
    assert.equal(en.t('ui.serve', { n: 12 }), 'Serve · +12');
    // The same template with a missing parameter keeps the token visible instead of printing
    // «undefined».
    assert.equal(t.t('ui.level'), 'Уровень {n}');
});

// The Russian plural rules are exercised on the numbers a player actually sees, including
// the 11–14 exception that a naive `n % 10` rule gets wrong.
test('Russian plural categories follow the language rule', () => {
    const cases = [[1, 'one'], [2, 'few'], [4, 'few'], [5, 'many'], [11, 'many'], [12, 'many'],
        [14, 'many'], [21, 'one'], [22, 'few'], [25, 'many'], [101, 'one'], [111, 'many'], [0, 'many']];
    for (const [n, category] of cases) assert.equal(pluralCategory('ru', n), category, String(n));
    assert.equal(pluralCategory('en', 1), 'one');
    assert.equal(pluralCategory('en', 2), 'many');
    assert.equal(pluralCategory('en', 5), 'many');
});

test('the counted nouns a player reads: 1 монета / 2 монеты / 5 монет; 1 очко / 2 очка / 5 очков', () => {
    assert.equal(t.count('ui.coin', 1), 'монета');
    assert.equal(t.count('ui.coin', 2), 'монеты');
    assert.equal(t.count('ui.coin', 5), 'монет');
    assert.equal(t.count('ui.xpPoint', 1), 'очко опыта');
    assert.equal(t.count('ui.xpPoint', 2), 'очка опыта');
    assert.equal(t.count('ui.xpPoint', 5), 'очков опыта');
    assert.equal(t.count('ui.orderWord', 3), 'заказа');
    assert.equal(t.count('ui.place', 6), 'мест');
    // English has two forms; the same call must not return a Russian noun.
    assert.equal(en.count('ui.coin', 1), 'coin');
    assert.equal(en.count('ui.coin', 2), 'coins');
    assert.equal(en.count('ui.coin', 5), 'coins');
});

// The numbers a player can actually meet in this chapter: a 12-coin order is «12 монет»,
// a 21-coin reward would be «21 монета». Read through the full sentence, not the noun alone.
test('plural nouns read correctly inside real sentences', () => {
    assert.equal(t.t('ui.feedback.order', { n: 12, coins: t.count('ui.coin', 12) }), 'Заказ выполнен. +12 монет');
    assert.equal(t.t('ui.feedback.order', { n: 1, coins: t.count('ui.coin', 1) }), 'Заказ выполнен. +1 монета');
    assert.equal(t.t('ui.feedback.order', { n: 2, coins: t.count('ui.coin', 2) }), 'Заказ выполнен. +2 монеты');
    assert.equal(t.t('ui.repairNeed', { n: 3, orders: t.count('ui.orderWord', 3) }), 'Выполните 3 заказа, чтобы обновить чайную.');
    assert.equal(t.t('ui.pantrySummary', { n: 1, total: 6, places: t.count('ui.place', 6) }), '1 из 6 мест занято');
    assert.equal(en.t('ui.feedback.order', { n: 2, coins: en.count('ui.coin', 2) }), 'Order served. +2 coins');
});

test('dialogue speakers are taken from the Russian canon, never retranslated', () => {
    campaign.campaign.repairs.forEach((repair, index) => {
        repair.dialogue.forEach((line, lineIndex) => {
            const name = line.split(':')[0].trim();
            const guest = campaign.campaign.guests.find(g => g.name === name);
            assert.ok(guest, line);
            assert.equal(dialogueSpeaker(index, lineIndex), guest.id);
            // The English line keeps the same speaker prefix, so the portrait cannot drift.
            assert.ok(content.en[repairDialogueKey(index, lineIndex)].startsWith(`${content.en[guestNameKey(guest.id)]}:`));
        });
    });
});

test('the English catalog has no Cyrillic in game text (names are transliterated)', () => {
    for (const [key, value] of Object.entries(content.en)) assert.doesNotMatch(value, /[А-Яа-яЁё]/, key);
    for (const [key, value] of Object.entries(ui.en)) assert.doesNotMatch(value, /[А-Яа-яЁё]/, key);
});
