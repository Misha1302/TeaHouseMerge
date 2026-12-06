import { decode } from '../core/save.js';
import type { Definition, State } from '../core/model.js';

// FR-24: two failures that used to share one message must be told apart.
// - access: the store cannot be opened at all; retrying after access returns is the remedy.
// - content: the store opens, but this version cannot read the record. The record is intact;
//   the player can take a copy of it or explicitly start over.
export const SAVE_ACCESS = 'SAVE_ACCESS';
export const SAVE_CONTENT = 'SAVE_CONTENT';
export type SaveFailure = typeof SAVE_ACCESS | typeof SAVE_CONTENT;
export class SaveError extends Error {
    constructor(readonly cause: SaveFailure, message: string) { super(message); this.name = 'SaveError'; }
}

export interface SavePort {
    loadOrCreate(first: State): Promise<State>;
    commit(expected: number, next: State): Promise<void>;
    /** The record exactly as the store holds it, for an honest copy. Never decoded. */
    readRaw(): Promise<unknown>;
    /** Delete the record. Only ever called after the player explicitly confirmed it. */
    reset(): Promise<void>;
}
export async function openSave(d: Definition, name = 'teahouse-spike'): Promise<SavePort> {
    let db: IDBDatabase;
    try {
        db = await new Promise<IDBDatabase>((resolve, reject) => { const r = indexedDB.open(name, 1); r.onupgradeneeded = () => r.result.createObjectStore('progress'); r.onsuccess = () => resolve(r.result); r.onerror = () => reject(r.error); r.onblocked = () => reject(Error('Storage blocked')); });
    }
    catch (e) {
        throw new SaveError(SAVE_ACCESS, `storage unavailable: ${String(e)}`);
    }
    db.onversionchange = () => db.close();
    function transaction<T>(mode: IDBTransactionMode, change: (store: IDBObjectStore, raw: unknown) => T): Promise<T> { return new Promise((resolve, reject) => { const tx = db.transaction('progress', mode); const store = tx.objectStore('progress'); const get = store.get('main'); let result: T; let failure: unknown; get.onsuccess = () => { try {
        result = change(store, get.result);
    }
    catch (e) {
        failure = e;
        tx.abort();
    } }; tx.oncomplete = () => resolve(result); tx.onabort = () => reject(failure ?? tx.error ?? Error('Storage aborted')); tx.onerror = () => { }; }); }
    // A record that opens fine but cannot be decoded is a content failure, not an access one.
    const read = (raw: unknown): State => {
        if (raw === undefined) throw Error('absent');
        try { return decode(raw, d); }
        catch (e) { throw new SaveError(SAVE_CONTENT, `unreadable record: ${String(e)}`); }
    };
    return {
        loadOrCreate: first => transaction('readwrite', (store, raw) => {
            if (raw === undefined) {
                store.add(first, 'main');
                return first;
            }
            const s = read(raw);
            if ((raw as {
                schema: number;
            }).schema === 0 || (raw as { content: string }).content !== s.content)
                store.put(s, 'main');
            return s;
        }),
        commit: (expected, next) => transaction('readwrite', (store, raw) => { if (raw === undefined || decode(raw, d).revision !== expected)
            throw Error('Progress changed in another tab'); if (next.revision !== expected + 1)
            throw Error('Bad revision'); store.put(decode(next, d), 'main'); }),
        readRaw: () => transaction('readonly', (_store, raw) => raw),
        reset: () => transaction('readwrite', (store, raw) => { if (raw !== undefined)
            store.delete('main'); })
    };
}
