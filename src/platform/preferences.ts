// Player preferences live in their own IndexedDB database, never inside the progress record.
// Clearing or migrating the campaign save cannot reset sound or motion, and a broken
// preferences record cannot touch the game state. AUTHOR_DECISION: defaults, the storage
// split and the value ranges are our own; Merge Teahouse reference parameters are unknown.
export type MotionPreference = 'system' | 'reduce';
/** FR-31: the player's language is a preference, never part of the progress record. */
export type Language = 'ru' | 'en';
export interface Preferences {
    schema: 1;
    sound: boolean;
    /** 0–100. A separate number so the slider survives mute. */
    volume: number;
    motion: MotionPreference;
    language: Language;
}
export const DEFAULT_PREFERENCES: Preferences = { schema: 1, sound: true, volume: 70, motion: 'system', language: 'ru' };
/** Any unknown, damaged or foreign record falls back to the same defaults, field by field. */
export function normalizePreferences(raw: unknown): Preferences {
    if (typeof raw !== 'object' || raw === null || (raw as { schema?: unknown }).schema !== 1) return { ...DEFAULT_PREFERENCES };
    const value = raw as Record<string, unknown>;
    const sound = typeof value.sound === 'boolean' ? value.sound : DEFAULT_PREFERENCES.sound;
    const volume = typeof value.volume === 'number' && Number.isFinite(value.volume)
        ? Math.round(Math.min(100, Math.max(0, value.volume)))
        : DEFAULT_PREFERENCES.volume;
    const motion = value.motion === 'reduce' || value.motion === 'system' ? value.motion : DEFAULT_PREFERENCES.motion;
    // The language field is additive: an old record without it opens in Russian, and a damaged
    // or unsupported value falls back to Russian instead of blanking every label.
    const language = value.language === 'en' || value.language === 'ru' ? value.language : DEFAULT_PREFERENCES.language;
    return { schema: 1, sound, volume, motion, language };
}
export interface PreferencesPort {
    load(): Promise<Preferences>;
    save(next: Preferences): Promise<void>;
}
// The database name and the store are deliberately different from the progress record
// (`teahouse-garden` / `progress`); deleting one leaves the other intact.
export async function openPreferences(name = 'teahouse-preferences'): Promise<PreferencesPort> {
    const db = await new Promise<IDBDatabase>((resolve, reject) => {
        const request = indexedDB.open(name, 1);
        request.onupgradeneeded = () => { if (!request.result.objectStoreNames.contains('settings'))
            request.result.createObjectStore('settings'); };
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error);
        request.onblocked = () => reject(Error('Preferences storage blocked'));
    });
    db.onversionchange = () => db.close();
    const read = () => new Promise<unknown>((resolve, reject) => {
        const tx = db.transaction('settings', 'readonly');
        const get = tx.objectStore('settings').get('main');
        get.onsuccess = () => resolve(get.result);
        tx.onerror = () => reject(tx.error);
    });
    const write = (value: Preferences) => new Promise<void>((resolve, reject) => {
        const tx = db.transaction('settings', 'readwrite');
        tx.objectStore('settings').put(value, 'main');
        tx.oncomplete = () => resolve();
        tx.onabort = () => reject(tx.error ?? Error('Preferences write aborted'));
    });
    return {
        load: async () => normalizePreferences(await read()),
        save: value => write(normalizePreferences(value)),
    };
}
