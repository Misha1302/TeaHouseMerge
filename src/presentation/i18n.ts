// The single place that decides which string a user sees. A view asks for a key, never
// branches on the language itself; missing keys fall back to Russian and are reported by
// tests, so `undefined` or a raw key can never reach the screen.
import { content, missingKeys, plural, translate, type Catalogs, type Locale } from '../content/locales.js';
import { ui } from './locales.js';

export type { Locale } from '../content/locales.js';
export type Params = Readonly<Record<string, string | number>>;

// Interface keys win over content keys on a name clash, which cannot happen today because
// the two prefixes (`ui.`/`error.` and `item.`/`order.`/…) are disjoint; the merge is still
// explicit so a future clash is a visible decision, not an accidental shadow.
export const catalogs: Catalogs = {
    ru: { ...ui.ru, ...content.ru },
    en: { ...ui.en, ...content.en },
};

export interface Translator {
    readonly locale: Locale;
    t(key: string, params?: Params): string;
    /** A counted noun: `count('ui.coin', 5)` is «монет» in RU and «coins» in EN. */
    count(key: string, n: number, params?: Params): string;
}

export function createTranslator(locale: Locale, source: Catalogs = catalogs): Translator {
    const t = (key: string, params?: Params) => translate(source, locale, key, params);
    return {
        locale,
        t,
        count: (key, n, params) => {
            const forms = (source[locale] ?? source.ru);
            const few = forms[`${key}.few`];
            const chosen = plural(locale, n, {
                one: forms[`${key}.one`] ?? '',
                ...(few === undefined ? {} : { few }),
                many: forms[`${key}.many`] ?? '',
            });
            // The noun itself may hold a placeholder; the number is always available.
            return chosen.replace(/\{(\w+)\}/g, (whole, name: string) => {
                if (name === 'n') return String(n);
                return params && Object.hasOwn(params, name) ? String(params[name]) : whole;
            });
        },
    };
}

/** Every key the interface or the content refers to must exist in English. */
export function untranslatedKeys(source: Catalogs = catalogs): string[] {
    return missingKeys(source, 'en');
}
