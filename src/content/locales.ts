// Localization catalogs. Russian is the canonical source: its keys are derived from the
// authored campaign data, so a content string can never exist without a key. English is
// our own translation, written for this project; no third-party dialogue is copied.
// AUTHOR_DECISION: the English wording and the glossary live in docs/workstreams/FR-31-localization.md.
import { campaign } from './campaign.js';

export type Locale = 'ru' | 'en';
export interface Catalogs {
    readonly ru: Readonly<Record<string, string>>;
    readonly en: Readonly<Record<string, string>>;
}

const ru: Record<string, string> = {};
const add = (key: string, value: string) => { ru[key] = value; };

for (const [kind, item] of Object.entries(campaign.items)) add(`item.${kind}.title`, item.title);
for (const guest of campaign.campaign.guests) add(`guest.${guest.id}.name`, guest.name);
for (const order of campaign.campaign.orders) {
    add(`order.${order.id}.title`, order.title);
    add(`order.${order.id}.speech`, order.speech);
    add(`order.${order.id}.reply`, order.reply);
}
campaign.campaign.repairs.forEach((repair, index) => {
    add(`repair.${index}.title`, repair.title);
    add(`repair.${index}.room`, repair.room);
    repair.dialogue.forEach((line, lineIndex) => add(`repair.${index}.dialogue.${lineIndex}`, line));
});
for (const collection of campaign.campaign.collections) add(`collection.${collection.id}.title`, collection.title);
for (const decoration of campaign.campaign.decorations.options) add(`decor.${decoration.id}.title`, decoration.title);
campaign.campaign.progression!.levels.forEach((level, index) => add(`level.${index + 1}.title`, level.title));
for (const unlock of campaign.campaign.progression!.unlocks) add(`unlock.${unlock.id}.title`, unlock.title);
add('room.derelict', 'Заброшенная чайная');

// Stable accessors for the view: the view names a key, never a Russian string.
export const guestIdByName: Readonly<Record<string, string>> = Object.fromEntries(
    campaign.campaign.guests.map(guest => [guest.name, guest.id]));
export const itemKey = (kind: string) => `item.${kind}.title`;
export const orderTitleKey = (id: string) => `order.${id}.title`;
export const orderSpeechKey = (id: string) => `order.${id}.speech`;
export const orderReplyKey = (id: string) => `order.${id}.reply`;
export const guestNameKey = (id: string) => `guest.${id}.name`;
export const repairTitleKey = (index: number) => `repair.${index}.title`;
export const repairRoomKey = (index: number) => `repair.${index}.room`;
export const repairDialogueKey = (index: number, line: number) => `repair.${index}.dialogue.${line}`;
export const collectionKey = (id: string) => `collection.${id}.title`;
export const decorKey = (id: string) => `decor.${id}.title`;
export const levelKey = (level: number) => `level.${level}.title`;
export const unlockKey = (id: string) => `unlock.${id}.title`;
// A dialogue line is authored as "Name: text"; the speaker id comes from the Russian canon,
// so a translation can never silently change who is talking.
export function dialogueSpeaker(index: number, line: number): string | undefined {
    const name = (ru[repairDialogueKey(index, line)] ?? '').split(':')[0]?.trim();
    return name ? guestIdByName[name] : undefined;
}

// Every key above, translated. A missing or empty value is a defect caught by
// tests/localization.test.mjs, not papered over with the Russian string.
const en: Record<string, string> = {
    'item.leaf.title': 'Tea leaf',
    'item.cup.title': 'Cup of tea',
    'item.pot.title': 'Tea pot',
    'item.tea-tray.title': 'Tea tray',
    'item.tea-set.title': 'Tea set',
    'item.flour.title': 'Flour',
    'item.dough.title': 'Dough',
    'item.bun.title': 'Bun',
    'item.pastry.title': 'Pastry',
    'item.cake.title': 'Cake',

    'guest.may.name': 'Mei',
    'guest.han.name': 'Han',
    'guest.lin.name': 'Lin',
    'guest.yun.name': 'Yun',
    'guest.bo.name': 'Bo',

    'order.welcome.title': 'Tea for Mei',
    'order.welcome.speech': 'I have come back to this house after a long road. May I have a simple cup of tea?',
    'order.welcome.reply': 'That is the very taste. Now I am home.',
    'order.breakfast.title': 'A warm breakfast',
    'order.breakfast.speech': 'The kiln in my workshop has gone cold and the work is waiting. Is there anything to go with tea?',
    'order.breakfast.reply': 'Now that is a breakfast! I will go shape pots with a full stomach.',
    'order.quiet-hour.title': 'A quiet tea break',
    'order.quiet-hour.speech': 'I want to set a table for two old friends. I need a tea pot and something soft.',
    'order.quiet-hour.reply': 'Let this hour be a quiet one.',
    'order.visitors.title': 'Friends meeting',
    'order.visitors.speech': 'The neighbours have come in from the fields. They would like a tea tray and something sweet for the talk.',
    'order.visitors.reply': 'The neighbours are pleased. Thank you for not turning them away.',
    'order.celebrate.title': 'A celebration by the window',
    'order.celebrate.speech': 'The workshop has finished a large commission. Shall we set the table by the window, as in the old years?',
    'order.celebrate.reply': 'There has not been a celebration like this here for many years.',
    'order.farewell.title': 'The last tea of the day',
    'order.farewell.speech': 'It is getting dark and I still have to get home. Give me something for the road.',
    'order.farewell.reply': 'With this I will make it all the way home.',
    'order.herbs.title': 'A brew for travellers',
    'order.herbs.speech': 'I have come from the village across the river. The road has chilled me: I need hot tea and something soft.',
    'order.herbs.reply': 'There, now I am warm. I will come back with a request of my own.',
    'order.boat-crew.title': 'A batch for the boat crew',
    'order.boat-crew.speech': 'The crew is waiting at the landing and the boat leaves soon. Put together a batch so they do not leave hungry.',
    'order.boat-crew.reply': 'The whole crew is fed. Here, you have earned it.',
    'order.promised.title': 'The promised gathering',
    'order.promised.speech': 'As I promised, I have come back: the village is gathering for a festival. I need a large tea pot and something to share.',
    'order.promised.reply': 'The festival will happen. That is your doing as well.',

    'repair.0.title': 'Tidy up by the window',
    'repair.0.room': 'The old tea house',
    'repair.0.dialogue.0': 'Mei: The light in here is completely different now!',
    'repair.0.dialogue.1': 'Mei: Let us make something to go with tea.',
    'repair.1.title': 'Refresh the tea hall',
    'repair.1.room': 'The bright tea house',
    'repair.1.dialogue.0': 'Han: I have not seen this tea house so cosy in a long while.',
    'repair.1.dialogue.1': 'Mei: Let people come here for warmth and quiet.',
    'repair.2.title': 'Open the tea garden',
    'repair.2.room': 'The tea house and garden',
    'repair.2.dialogue.0': 'Lin: The scent of tea carries all the way to the garden.',
    'repair.2.dialogue.1': 'Mei: We are open! Thank you for bringing this house back to life.',

    'collection.tea-chain.title': 'Tea collection',
    'collection.bakery-chain.title': 'Baking collection',

    'decor.vase.title': 'Flower vase',
    'decor.bonsai.title': 'Miniature bonsai',
    'decor.crane.title': 'Golden crane',

    'level.1.title': 'Apprentice',
    'level.2.title': 'Assistant',
    'level.3.title': 'Tea master',
    'level.4.title': 'Garden keeper',
    'unlock.recipe-hint.title': 'Recipe hint',
    'unlock.album-hints.title': 'Album names',
    'unlock.guest-preview.title': 'Next guest',

    'room.derelict': 'The abandoned tea house',
};

export const content: Catalogs = { ru, en };

// The Russian plural rules: 1 очко, 2 очка, 5 очков; 11 очков, 21 очко.
// English has two forms, so `few` falls back to `many` there.
export type PluralCategory = 'one' | 'few' | 'many';
export function pluralCategory(locale: Locale, n: number): PluralCategory {
    const value = Math.abs(Math.trunc(n));
    if (locale === 'en') return value === 1 ? 'one' : 'many';
    const mod10 = value % 10, mod100 = value % 100;
    if (mod10 === 1 && mod100 !== 11) return 'one';
    if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return 'few';
    return 'many';
}
export function plural(locale: Locale, n: number, forms: { one: string; few?: string; many: string }): string {
    const category = pluralCategory(locale, n);
    if (category === 'few') return forms.few ?? forms.many;
    return category === 'one' ? forms.one : forms.many;
}
// A missing key in the chosen locale shows the Russian string; a key missing everywhere
// is reported by missingKeys() and never rendered as `undefined` or as the key itself.
export function translate(catalogs: Catalogs, locale: Locale, key: string,
    params?: Readonly<Record<string, string | number>>): string {
    const value = catalogs[locale]?.[key] ?? catalogs.ru[key] ?? '';
    if (!params) return value;
    return value.replace(/\{(\w+)\}/g, (whole, name: string) =>
        Object.hasOwn(params, name) ? String(params[name]) : whole);
}
// Which plural forms each language must actually provide. English has two forms, so a
// `*.few` entry is not missing there; it would be a defect to demand it.
const PLURAL_FORMS: Record<Locale, readonly string[]> = { ru: ['one', 'few', 'many'], en: ['one', 'many'] };
export function missingKeys(catalogs: Catalogs, locale: Locale): string[] {
    if (locale === 'ru') return [];
    const missing: string[] = [];
    for (const key of Object.keys(catalogs.ru)) {
        const match = /^(.*)\.(one|few|many)$/.exec(key);
        if (match) {
            const [, base, form] = match;
            if (!PLURAL_FORMS[locale].includes(form!)) continue;
            if (!catalogs[locale][`${base}.${form}`]) missing.push(key);
            continue;
        }
        if (!catalogs[locale][key]) missing.push(key);
    }
    return missing;
}
export function orphanKeys(catalogs: Catalogs, locale: Locale): string[] {
    const known = (key: string) => {
        const match = /^(.*)\.(one|few|many)$/.exec(key);
        return Object.hasOwn(catalogs.ru, key) || Boolean(match && Object.hasOwn(catalogs.ru, `${match[1]}.one`));
    };
    return Object.keys(catalogs[locale]).filter(key => !known(key));
}
