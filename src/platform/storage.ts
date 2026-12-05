import { decode } from '../core/save.js';
import type { Definition, State } from '../core/model.js';
export interface SavePort {
    loadOrCreate(first: State): Promise<State>;
    commit(expected: number, next: State): Promise<void>;
}
export async function openSave(d: Definition, name = 'teahouse-spike'): Promise<SavePort> {
    const db = await new Promise<IDBDatabase>((resolve, reject) => { const r = indexedDB.open(name, 1); r.onupgradeneeded = () => r.result.createObjectStore('progress'); r.onsuccess = () => resolve(r.result); r.onerror = () => reject(r.error); r.onblocked = () => reject(Error('Storage blocked')); });
    db.onversionchange = () => db.close();
    function transaction<T>(change: (store: IDBObjectStore, raw: unknown) => T): Promise<T> { return new Promise((resolve, reject) => { const tx = db.transaction('progress', 'readwrite'); const store = tx.objectStore('progress'); const get = store.get('main'); let result: T; let failure: unknown; get.onsuccess = () => { try {
        result = change(store, get.result);
    }
    catch (e) {
        failure = e;
        tx.abort();
    } }; tx.oncomplete = () => resolve(result); tx.onabort = () => reject(failure ?? tx.error ?? Error('Storage aborted')); tx.onerror = () => { }; }); }
    return { loadOrCreate: first => transaction((store, raw) => { if (raw === undefined) {
            store.add(first, 'main');
            return first;
        } const s = decode(raw, d); if ((raw as {
            schema: number;
        }).schema === 0 || (raw as { content: string }).content !== s.content)
            store.put(s, 'main'); return s; }), commit: (expected, next) => transaction((store, raw) => { if (raw === undefined || decode(raw, d).revision !== expected)
            throw Error('Progress changed in another tab'); if (next.revision !== expected + 1)
            throw Error('Bad revision'); store.put(decode(next, d), 'main'); }) };
}
