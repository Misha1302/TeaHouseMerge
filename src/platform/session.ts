import { reduce, type State, type Command, type Definition, type Result } from '../core/model.js';
import type { SavePort } from './storage.js';
export class Session {
    #state: State;
    #busy = false;
    #listeners = new Set<() => void>();
    constructor(first: State, private readonly d: Definition, private readonly saves: SavePort) { this.#state = first; }
    get snapshot() { return this.#state; }
    get busy() { return this.#busy; }
    subscribe(fn: () => void) { this.#listeners.add(fn); return () => this.#listeners.delete(fn); }
    async dispatch(command: Command): Promise<Result> { if (this.#busy)
        return { ok: false, reason: 'BUSY', state: this.#state }; const result = reduce(this.#state, command, this.d); if (!result.ok)
        return result; this.#busy = true; try {
        await this.saves.commit(this.#state.revision, result.state);
    }
    catch {
        return { ok: false, reason: 'SAVE', state: this.#state };
    }
    finally {
        this.#busy = false;
    } this.#state = result.state; for (const fn of this.#listeners) {
        try {
            fn();
        }
        catch (e) {
            console.error('Presentation observer failed', e);
        }
    } return result; }
}
