export type Item = {
    readonly id: number;
    readonly kind: string;
};
export type Definition = {
    readonly version: string;
    readonly cols: number;
    readonly rows: number;
    readonly blocked: readonly number[];
    readonly items: Readonly<Record<string, {
        readonly title: string;
        readonly next: string | null;
    }>>;
    readonly generator: {
        readonly cost: number;
        readonly outputs: readonly {
            readonly kind: string;
            readonly weight: number;
        }[];
    };
    readonly economy: {
        readonly cap: number;
        readonly interval: number;
    };
    readonly order: {
        readonly id: string;
        readonly needs: readonly string[];
        readonly reward: number;
    };
    readonly initial: readonly (string | null)[];
};
export type State = {
    readonly schema: 1;
    readonly content: string;
    readonly revision: number;
    readonly board: readonly (Item | null)[];
    readonly nextId: number;
    readonly energy: number;
    readonly coins: number;
    readonly orderDone: boolean;
    readonly rng: number;
    readonly clock: number;
    readonly deadline: number | null;
};
export type Command = {
    readonly revision: number;
    readonly now: number;
} & ({
    readonly type: 'move';
    readonly from: number;
    readonly to: number;
} | {
    readonly type: 'generate';
} | {
    readonly type: 'order';
} | {
    readonly type: 'tick';
});
export type Result = {
    readonly ok: true;
    readonly state: State;
    readonly effect: 'move' | 'merge' | 'generate' | 'order' | 'tick';
} | {
    readonly ok: false;
    readonly reason: string;
    readonly state: State;
};
const nat = (x: unknown): x is number => typeof x === 'number' && Number.isSafeInteger(x) && x >= 0;
export const freeze = (s: State): State => Object.freeze({ ...s, board: Object.freeze(s.board.map(i => i ? Object.freeze({ ...i }) : null)) });
export function validateDefinition(d: Definition): void {
    const has = (k: string) => Object.hasOwn(d.items, k);
    if (!d.version || !nat(d.cols) || !nat(d.rows) || d.cols < 1 || d.rows < 1 || d.cols * d.rows !== d.initial.length || d.initial.length > 100 || new Set(d.blocked).size !== d.blocked.length || d.blocked.some(i => !nat(i) || i >= d.initial.length || d.initial[i] !== null))
        throw Error('board config');
    for (const [k, item] of Object.entries(d.items)) {
        if (!item.title || !k || item.next !== null && !has(item.next))
            throw Error('item link');
        const seen = new Set<string>();
        let cursor: string | null = k;
        while (cursor !== null) {
            if (seen.has(cursor))
                throw Error('merge cycle');
            seen.add(cursor);
            cursor = d.items[cursor]?.next ?? null;
        }
    }
    const weights = d.generator.outputs.reduce((sum, o) => sum + o.weight, 0);
    if (d.initial.some(k => k !== null && !has(k)) || !nat(d.generator.cost) || d.generator.cost < 1 || d.generator.cost > d.economy.cap || !nat(d.economy.cap) || !nat(d.economy.interval) || d.economy.interval < 1 || !nat(weights) || weights < 1 || d.generator.outputs.some(o => !has(o.kind) || !nat(o.weight) || o.weight < 1) || !d.order.id || !d.order.needs.length || d.order.needs.some(k => !has(k)) || !nat(d.order.reward))
        throw Error('invalid content');
}
export function initial(d: Definition, now: number, seed = 123): State { if (!nat(now) || !nat(seed) || seed > 0xffffffff)
    throw Error('initial clock/seed'); validateDefinition(d); let nextId = 1; return freeze({ schema: 1, content: d.version, revision: 0, board: d.initial.map(k => k === null ? null : { id: nextId++, kind: k }), nextId, energy: d.economy.cap, coins: 0, orderDone: false, rng: seed, clock: now, deadline: null }); }
export function validateState(x: unknown, d: Definition): State {
    if (typeof x !== 'object' || x === null)
        throw Error('invalid save');
    const s = x as State;
    if (s.schema !== 1 || s.content !== d.version || !nat(s.revision) || !nat(s.nextId) || s.nextId < 1 || !nat(s.energy) || s.energy > d.economy.cap || !nat(s.coins) || typeof s.orderDone !== 'boolean' || !nat(s.rng) || s.rng > 0xffffffff || !nat(s.clock) || !Array.isArray(s.board) || s.board.length !== d.initial.length || (s.energy === d.economy.cap ? s.deadline !== null : (!nat(s.deadline) || s.deadline <= s.clock || s.deadline - s.clock > d.economy.interval)))
        throw Error('invalid save fields');
    const ids = new Set<number>();
    for (let i = 0; i < s.board.length; i++) {
        const item = s.board[i];
        if (item === null)
            continue;
        if (!item || typeof item !== 'object' || !nat(item.id) || item.id < 1 || item.id >= s.nextId || ids.has(item.id) || typeof item.kind !== 'string' || !Object.hasOwn(d.items, item.kind) || d.blocked.includes(i))
            throw Error('invalid item');
        ids.add(item.id);
    }
    return freeze(s);
}
export function ready(s: State, d: Definition): number[] | null { if (s.orderDone)
    return null; const used: number[] = []; for (const kind of d.order.needs) {
    const i = s.board.findIndex((it, j) => it?.kind === kind && !used.includes(j));
    if (i < 0)
        return null;
    used.push(i);
} return used; }
export function reduce(s: State, c: Command, d: Definition): Result {
    const fail = (reason: string): Result => ({ ok: false, reason, state: s });
    if (c.revision !== s.revision)
        return fail('STALE');
    if (!nat(c.now) || s.revision >= Number.MAX_SAFE_INTEGER)
        return fail('INVALID');
    const now = Math.max(s.clock, c.now);
    let energy = s.energy, deadline = s.deadline;
    const board = [...s.board];
    let coins = s.coins, nextId = s.nextId, orderDone = s.orderDone, rng = s.rng;
    let effect: Extract<Result, {
        ok: true;
    }>['effect'] = 'tick';
    if (deadline !== null && now >= deadline) {
        const n = Math.min(d.economy.cap - energy, 1 + Math.floor((now - deadline) / d.economy.interval));
        energy += n;
        deadline = energy === d.economy.cap ? null : deadline + n * d.economy.interval;
    }
    switch (c.type) {
        case 'move': {
            const { from, to } = c;
            if (!nat(from) || !nat(to) || from >= board.length || to >= board.length || from === to || d.blocked.includes(from) || d.blocked.includes(to))
                return fail('CELL');
            const a = board[from], b = board[to];
            if (!a)
                return fail('EMPTY');
            if (b) {
                const next = d.items[a.kind]?.next;
                if (a.kind !== b.kind || !next)
                    return fail('PAIR');
                board[to] = { id: nextId++, kind: next };
                effect = 'merge';
            }
            else {
                board[to] = a;
                effect = 'move';
            }
            board[from] = null;
            break;
        }
        case 'generate': {
            const i = board.findIndex((it, j) => it === null && !d.blocked.includes(j));
            if (i < 0)
                return fail('FULL');
            if (energy < d.generator.cost)
                return fail('ENERGY');
            rng = (Math.imul(rng, 1664525) + 1013904223) >>> 0;
            const total = d.generator.outputs.reduce((a, b) => a + b.weight, 0);
            let r = rng / 4294967296 * total;
            let output = d.generator.outputs[0];
            for (const o of d.generator.outputs) {
                if (r < o.weight) {
                    output = o;
                    break;
                }
                r -= o.weight;
            }
            if (!output)
                return fail('CONFIG');
            board[i] = { id: nextId++, kind: output.kind };
            energy -= d.generator.cost;
            deadline ??= now + d.economy.interval;
            effect = 'generate';
            break;
        }
        case 'order': {
            const used = ready(s, d);
            if (!used)
                return fail('ORDER');
            for (const i of used)
                board[i] = null;
            coins += d.order.reward;
            orderDone = true;
            effect = 'order';
            break;
        }
        case 'tick':
            if (energy === s.energy)
                return fail('NO_CHANGE');
            break;
        default: return fail('INVALID');
    }
    try {
        return { ok: true, effect, state: validateState({ schema: 1, content: s.content, revision: s.revision + 1, board, nextId, energy, coins, orderDone, rng, clock: now, deadline }, d) };
    }
    catch {
        return fail('LIMIT');
    }
}
