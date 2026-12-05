export type Item = {
    readonly id: number;
    readonly kind: string;
};
type Generator = { readonly cost: number; readonly outputs: readonly { readonly kind: string; readonly weight: number }[] };
export type Order = { readonly id: string; readonly needs: readonly string[]; readonly reward: number; readonly guest?: string; readonly title?: string };
export type Renovation = { readonly title: string; readonly room: string; readonly cost: number; readonly afterOrders: number; readonly unlock: readonly number[]; readonly dialogue: readonly string[] };
export type Campaign = { readonly orders: readonly Order[]; readonly secondary: Generator; readonly repairs: readonly Renovation[]; readonly pantrySlots?: number };
export type Progress = { readonly orders: number; readonly repairs: number; readonly line: number };
export type Definition = {
    readonly version: string;
    readonly cols: number;
    readonly rows: number;
    readonly blocked: readonly number[];
    readonly items: Readonly<Record<string, {
        readonly title: string;
        readonly next: string | null;
    }>>;
    readonly generator: Generator;
    readonly economy: {
        readonly cap: number;
        readonly interval: number;
    };
    readonly order: Order;
    readonly initial: readonly (string | null)[];
    readonly campaign?: Campaign;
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
    readonly progress?: Progress;
    readonly pantry?: readonly (Item | null)[];
};
export type Command = {
    readonly revision: number;
    readonly now: number;
} & ({
    readonly type: 'move';
    readonly from: number;
    readonly to: number;
} | {
    readonly type: 'generate'; readonly generator?: 'secondary';
} | {
    readonly type: 'order';
} | {
    readonly type: 'tick' | 'repair' | 'dialogue';
} | {
    readonly type: 'discard' | 'store'; readonly cell: number;
} | {
    readonly type: 'retrieve'; readonly slot: number;
});
export type Result = {
    readonly ok: true;
    readonly state: State;
    readonly effect: 'move' | 'merge' | 'generate' | 'order' | 'tick' | 'repair' | 'dialogue' | 'discard' | 'store' | 'retrieve';
} | {
    readonly ok: false;
    readonly reason: string;
    readonly state: State;
};
const nat = (x: unknown): x is number => typeof x === 'number' && Number.isSafeInteger(x) && x >= 0;
function freezeItems(items: readonly (Item | null)[]): readonly (Item | null)[] {
    return Object.freeze(items.map(i => i ? Object.freeze({ ...i }) : null));
}
export const freeze = (s: State): State => Object.freeze({
    ...s,
    ...(s.progress ? { progress: Object.freeze({ ...s.progress }) } : {}),
    ...(s.pantry ? { pantry: freezeItems(s.pantry) } : {}),
    board: freezeItems(s.board)
});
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
    if (d.campaign) {
        const { orders, secondary, repairs, pantrySlots } = d.campaign;
        if (pantrySlots !== undefined && (!nat(pantrySlots) || pantrySlots < 1 || pantrySlots > 100)) throw Error('pantry capacity');
        if (!orders.length || orders[0]?.id !== d.order.id || orders[0]?.reward !== d.order.reward || orders[0]?.needs.join('\0') !== d.order.needs.join('\0') || new Set(orders.map(o => o.id)).size !== orders.length || orders.some(o => !o.id || !o.needs.length || o.needs.some(k => !has(k)) || !nat(o.reward)))
            throw Error('campaign orders');
        if (!nat(secondary.cost) || secondary.cost < 1 || secondary.cost > d.economy.cap || !nat(secondary.outputs.reduce((n, o) => n + o.weight, 0)) || !secondary.outputs.length || secondary.outputs.some(o => !has(o.kind) || !nat(o.weight) || o.weight < 1))
            throw Error('campaign generator');
        const reachable = new Set<string>();
        for (const output of [...d.generator.outputs, ...secondary.outputs]) {
            let kind: string | null = output.kind;
            while (kind !== null && !reachable.has(kind)) {
                reachable.add(kind);
                kind = d.items[kind]?.next ?? null;
            }
        }
        if (!nat(orders.reduce((n, o) => n + o.reward, 0)) || orders.some(o => o.needs.length > d.initial.length - d.blocked.length || o.needs.some(k => !reachable.has(k))))
            throw Error('campaign unreachable order');
        const unlocked = new Set<number>();
        let spent = 0, prev = 0;
        for (const r of repairs) {
            spent += r.cost;
            if (!r.title || !r.room || !nat(r.cost) || !nat(spent) || !nat(r.afterOrders) || r.afterOrders < prev || r.afterOrders > orders.length || spent > orders.slice(0, r.afterOrders).reduce((n, o) => n + o.reward, 0) || !r.dialogue.length || r.dialogue.some(l => !l))
                throw Error('campaign repair');
            prev = r.afterOrders;
            for (const i of r.unlock) {
                if (!d.blocked.includes(i) || unlocked.has(i)) throw Error('campaign unlock');
                unlocked.add(i);
            }
        }
    }
}
export function initial(d: Definition, now: number, seed = 123): State {
    if (!nat(now) || !nat(seed) || seed > 0xffffffff)
        throw Error('initial clock/seed');
    validateDefinition(d);
    let nextId = 1;
    return freeze({
        schema: 1, content: d.version, revision: 0,
        board: d.initial.map(k => k === null ? null : { id: nextId++, kind: k }),
        nextId, energy: d.economy.cap, coins: 0, orderDone: false, rng: seed, clock: now, deadline: null,
        ...(d.campaign ? { progress: { orders: 0, repairs: 0, line: 0 } } : {}),
        ...(d.campaign?.pantrySlots ? { pantry: Array.from({ length: d.campaign.pantrySlots }, () => null) } : {})
    });
}
export function validateState(x: unknown, d: Definition): State {
    if (typeof x !== 'object' || x === null)
        throw Error('invalid save');
    const s = x as State;
    if (s.schema !== 1 || s.content !== d.version || !nat(s.revision) || !nat(s.nextId) || s.nextId < 1 || !nat(s.energy) || s.energy > d.economy.cap || !nat(s.coins) || typeof s.orderDone !== 'boolean' || !nat(s.rng) || s.rng > 0xffffffff || !nat(s.clock) || !Array.isArray(s.board) || s.board.length !== d.initial.length || (s.energy === d.economy.cap ? s.deadline !== null : (!nat(s.deadline) || s.deadline <= s.clock || s.deadline - s.clock > d.economy.interval)))
        throw Error('invalid save fields');
    if (d.campaign) {
        const p = s.progress;
        if (!p || !nat(p.orders) || p.orders > d.campaign.orders.length || !nat(p.repairs) || p.repairs > d.campaign.repairs.length || !nat(p.line) || p.line > (d.campaign.repairs[p.repairs - 1]?.dialogue.length ?? 0) || s.orderDone !== (p.orders === d.campaign.orders.length))
            throw Error('invalid campaign progress');
        const completed = d.campaign.repairs.slice(0, p.repairs);
        if (completed.some(r => r.afterOrders > p.orders) || s.coins !== d.campaign.orders.slice(0, p.orders).reduce((n, o) => n + o.reward, 0) - completed.reduce((n, r) => n + r.cost, 0))
            throw Error('invalid campaign economy');
    } else if (s.progress !== undefined) throw Error('unexpected campaign progress');
    const capacity = d.campaign?.pantrySlots;
    if (capacity !== undefined ? (!Array.isArray(s.pantry) || s.pantry.length !== capacity) : s.pantry !== undefined)
        throw Error('invalid pantry');
    const ids = new Set<number>();
    function validateItem(item: Item | null | undefined) {
        if (item === null) return;
        if (!item || typeof item !== 'object' || !nat(item.id) || item.id < 1 || item.id >= s.nextId || ids.has(item.id) || typeof item.kind !== 'string' || !Object.hasOwn(d.items, item.kind))
            throw Error('invalid item');
        ids.add(item.id);
    }
    for (let i = 0; i < s.board.length; i++) {
        const item = s.board[i];
        if (item !== null && locked(s, d, i)) throw Error('item in locked cell');
        validateItem(item);
    }
    if (s.pantry) for (const item of s.pantry) validateItem(item);
    return freeze(s);
}
export function locked(s: State, d: Definition, i: number): boolean {
    return d.blocked.includes(i) && !d.campaign?.repairs.slice(0, s.progress?.repairs ?? 0).some(r => r.unlock.includes(i));
}
export function currentOrder(s: State, d: Definition): Order | undefined {
    return s.orderDone ? undefined : d.campaign ? d.campaign.orders[s.progress?.orders ?? 0] : d.order;
}
export function currentRepair(s: State, d: Definition): Renovation | undefined {
    return d.campaign?.repairs[s.progress?.repairs ?? 0];
}
export function currentDialogue(s: State, d: Definition): string | undefined {
    return d.campaign?.repairs[(s.progress?.repairs ?? 0) - 1]?.dialogue[s.progress?.line ?? 0];
}
export function ready(s: State, d: Definition): number[] | null {
    const order = currentOrder(s, d);
    if (!order) return null;
    const used: number[] = [];
    for (const kind of order.needs) {
        const i = s.board.findIndex((it, j) => it?.kind === kind && !used.includes(j));
        if (i < 0) return null;
        used.push(i);
    }
    return used;
}
// A shared projection for drag eligibility and reducer preconditions.
export function moveReason(s: State, d: Definition, from: number, to: number): string | null {
    if (!nat(from) || !nat(to) || from >= s.board.length || to >= s.board.length || from === to || locked(s, d, from) || locked(s, d, to))
        return 'CELL';
    const a = s.board[from], b = s.board[to];
    if (!a) return 'EMPTY';
    if (b && (a.kind !== b.kind || !d.items[a.kind]?.next)) return 'PAIR';
    return null;
}
export function reduce(s: State, c: Command, d: Definition): Result {
    const fail = (reason: string): Result => ({ ok: false, reason, state: s });
    if (c.revision !== s.revision)
        return fail('STALE');
    if (!nat(c.now) || s.revision >= Number.MAX_SAFE_INTEGER)
        return fail('INVALID');
    const now = Math.max(s.clock, c.now);
    let energy = s.energy, deadline = s.deadline;
    const board = [...s.board];
    const pantry = s.pantry ? [...s.pantry] : undefined;
    let progress = s.progress;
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
            const reason = moveReason(s, d, from, to);
            if (reason) return fail(reason);
            const a = board[from]!, b = board[to];
            if (b) {
                board[to] = { id: nextId++, kind: d.items[a.kind]!.next! };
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
            if (c.generator !== undefined && c.generator !== 'secondary') return fail('CONFIG');
            const generator = c.generator === 'secondary' ? d.campaign?.secondary : d.generator;
            if (!generator) return fail('CONFIG');
            const i = board.findIndex((it, j) => it === null && !locked(s, d, j));
            if (i < 0)
                return fail('FULL');
            if (energy < generator.cost)
                return fail('ENERGY');
            rng = (Math.imul(rng, 1664525) + 1013904223) >>> 0;
            const total = generator.outputs.reduce((a, b) => a + b.weight, 0);
            let r = rng / 4294967296 * total;
            let output = generator.outputs[0];
            for (const o of generator.outputs) {
                if (r < o.weight) {
                    output = o;
                    break;
                }
                r -= o.weight;
            }
            if (!output)
                return fail('CONFIG');
            board[i] = { id: nextId++, kind: output.kind };
            energy -= generator.cost;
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
            coins += currentOrder(s, d)!.reward;
            if (d.campaign && progress) {
                progress = { ...progress, orders: progress.orders + 1 };
                orderDone = progress.orders === d.campaign.orders.length;
            } else orderDone = true;
            effect = 'order';
            break;
        }
        case 'repair': {
            const r = currentRepair(s, d);
            if (!progress || !r || currentDialogue(s, d) || progress.orders < r.afterOrders || coins < r.cost) return fail('REPAIR');
            coins -= r.cost;
            progress = { ...progress, repairs: progress.repairs + 1, line: 0 };
            effect = 'repair';
            break;
        }
        case 'dialogue':
            if (!progress || !currentDialogue(s, d)) return fail('DIALOGUE');
            progress = { ...progress, line: progress.line + 1 };
            effect = 'dialogue';
            break;
        case 'store': {
            if (!pantry || !nat(c.cell) || locked(s, d, c.cell) || !board[c.cell]) return fail('CELL');
            const slot = pantry.indexOf(null);
            if (slot < 0) return fail('PANTRY_FULL');
            pantry[slot] = board[c.cell]!;
            board[c.cell] = null;
            effect = 'store';
            break;
        }
        case 'retrieve': {
            if (!pantry || !nat(c.slot) || !pantry[c.slot]) return fail('PANTRY_EMPTY');
            const cell = board.findIndex((item, i) => item === null && !locked(s, d, i));
            if (cell < 0) return fail('FULL');
            board[cell] = pantry[c.slot]!;
            pantry[c.slot] = null;
            effect = 'retrieve';
            break;
        }
        case 'discard':
            if (!d.campaign || !nat(c.cell) || !board[c.cell] || locked(s, d, c.cell)) return fail('CELL');
            board[c.cell] = null;
            effect = 'discard';
            break;
        case 'tick':
            if (energy === s.energy)
                return fail('NO_CHANGE');
            break;
        default: return fail('INVALID');
    }
    try {
        return { ok: true, effect, state: validateState({ schema: 1, content: s.content, revision: s.revision + 1, board, nextId, energy, coins, orderDone, rng, clock: now, deadline, ...(progress ? { progress } : {}), ...(pantry ? { pantry } : {}) }, d) };
    }
    catch {
        return fail('LIMIT');
    }
}
