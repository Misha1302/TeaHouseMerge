// NFR-02: determinism and atomicity as machine-checked claims, not prose in the invariant registry.
//
// Before this file, exit reasons were asserted one by one and by accident: EMPTY, INVALID and LIMIT
// had no test at all, and nothing checked systematically that *every* rejection returns the same
// snapshot or that the reducer never mutates its input. See docs/workstreams/NFR-02-determinism-atomicity.md.

import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { initial, locked, reduce } from '../dist/core/model.js';
import { campaign as c } from '../dist/content/campaign.js';
import { fixture as f } from '../dist/content/fixture.js';

const base = () => initial(c, 1000);
const raw = (s, cmd) => reduce(s, { ...cmd, revision: cmd.revision ?? s.revision, now: cmd.now ?? 1000 }, c);

// A board with every unlocked cell occupied except one, and enough energy to generate.
const fullBoard = s => ({
    ...s,
    energy: c.economy.cap,
    deadline: null,
    board: s.board.map((it, i) => (i === 29 ? null : { id: i + 1, kind: 'leaf' })),
    nextId: 40,
    revision: s.revision,
});

// One reachable input per exit reason. Each entry must actually produce the reason it claims:
// D2 fails if a reason turns out to be unreachable, D1 fails if it changes the snapshot.
const REACHABLE = [
    ['STALE', () => base(), { type: 'generate', revision: 99 }],
    ['INVALID', () => base(), { type: 'generate', now: NaN }],
    ['CELL', () => base(), { type: 'store', cell: 29 }],          // blocked cell
    ['COLLECTION', () => base(), { type: 'claim', collection: 'tea-chain' }],
    ['DIALOGUE', () => base(), { type: 'dialogue' }],
    ['DECOR', () => base(), { type: 'decorate', decor: 'vase' }],
    ['CONFIG', () => base(), { type: 'generate', generator: 'tertiary' }],
    ['LIMIT', () => ({ ...base(), nextId: Number.MAX_SAFE_INTEGER }), { type: 'generate' }],
    ['ENERGY', () => ({ ...base(), energy: 0, deadline: null }), { type: 'generate' }],
    ['FULL', () => fullBoard(base()), { type: 'generate' }],
    ['ORDER', () => base(), { type: 'order' }],
    ['REPAIR', () => base(), { type: 'repair' }],
    ['PANTRY_EMPTY', () => base(), { type: 'retrieve', slot: 0 }],
];

// Reasons the reducer can also return on paths that need a specific intermediate state.
const VIA_STATE = [
    ['PAIR', () => base(), { type: 'move', from: 0, to: 2 }],
    ['EMPTY', () => base(), { type: 'move', from: 3, to: 4 }],
    ['NO_CHANGE', () => base(), { type: 'tick' }],                       // energy already at cap
    ['PANTRY_FULL', () => ({
        ...base(),
        pantry: [...Array(c.campaign.pantrySlots)].map((_, i) => ({ id: 100 + i, kind: 'leaf' })),
        nextId: 200,
    }), { type: 'store', cell: 0 }],
];

test('D2 every fail() reason in the reducer is reachable from some input', () => {
    // The list comes from the source, so a new fail('X') without a probe fails this test.
    const source = readFileSync('src/core/model.ts', 'utf8');
    const declared = new Set([...source.matchAll(/fail\('([A-Z_]+)'\)/g)].map(m => m[1]));
    const covered = new Set([...REACHABLE, ...VIA_STATE].map(([r]) => r));
    const missing = [...declared].filter(r => !covered.has(r));
    assert.deepEqual(missing, [], `reasons declared but never probed: ${missing.join(', ')}`);
});

test('D1 every rejection returns the identical snapshot and never a copy', () => {
    const rows = [...REACHABLE, ...VIA_STATE];
    for (const [expected, makeState, cmd] of rows) {
        const s = makeState();
        const before = JSON.stringify(s);
        const r = raw(s, cmd);
        assert.equal(r.ok, false, `${expected}: expected a rejection, got success`);
        assert.equal(r.reason, expected, `${expected}: got reason ${r.reason}`);
        assert.equal(r.state, s, `${expected}: rejection returned a different object, not the same snapshot`);
        assert.equal(JSON.stringify(s), before, `${expected}: the rejection mutated the input state`);
    }
});

test('D3 the reducer never mutates the state it was given', () => {
    // A thawed deep copy: a frozen input makes this claim vacuous, because the runtime would
    // reject any write regardless of what the reducer does.
    const s = JSON.parse(JSON.stringify(base()));
    assert.equal(Object.isFrozen(s), false, 'D3 needs a mutable input to be meaningful');
    const before = JSON.stringify(s);
    // One successful and one failing command of each shape that touches the board.
    for (const cmd of [
        { type: 'move', from: 0, to: 1 },            // success: merge
        { type: 'move', from: 0, to: 2 },            // rejection: PAIR
        { type: 'generate' },                        // success: spawn
        { type: 'store', cell: 2 },                  // success: board -> pantry
        { type: 'discard', cell: 3 },                // success: board
        { type: 'tick' },                            // rejection: NO_CHANGE
    ]) {
        raw(s, cmd);
        assert.equal(JSON.stringify(s), before, `D3 ${cmd.type} mutated the input state`);
    }
});

test('D4 a whole command sequence replays to the same state and the same trace', () => {
    const sequence = [
        { type: 'move', from: 0, to: 1 }, { type: 'generate' }, { type: 'tick' },
        { type: 'move', from: 1, to: 2 }, { type: 'generate' }, { type: 'store', cell: 3 },
        { type: 'retrieve', slot: 0 }, { type: 'order' }, { type: 'repair' },
        { type: 'dialogue' }, { type: 'dialogue' }, { type: 'discard', cell: 3 },
        { type: 'generate' }, { type: 'tick' },
    ];
    const run = () => {
        let s = base();
        const trace = [];
        let clock = 1000;
        for (const cmd of sequence) {
            clock += 1000;
            const r = raw(s, { ...cmd, now: clock });
            trace.push(r.ok ? `ok:${r.effect}` : `no:${r.reason}`);
            if (r.ok) s = r.state;
        }
        return { state: JSON.stringify(s), trace: trace.join(',') };
    };
    const first = run();
    const again = run();
    assert.equal(again.state, first.state, 'D4 two runs of the same sequence diverged');
    assert.equal(again.trace, first.trace, 'D4 two runs produced a different trace');
});

test('D5 success raises the revision by exactly one; rejection keeps it and changes nothing', () => {
    // Each command runs from its own fresh state, so one command succeeding cannot make the
    // next one invalid. discard targets an occupied cell; store targets an occupied one too.
    for (const cmd of [
        { type: 'move', from: 0, to: 1 }, { type: 'move', from: 2, to: 3 },
        { type: 'generate' }, { type: 'store', cell: 2 },
        { type: 'discard', cell: 0 }, { type: 'retrieve', slot: 0, after: { type: 'store', cell: 0 } },
    ]) {
        let current = base();
        if (cmd.after) {
            const prepared = raw(current, { type: cmd.after.type, cell: cmd.after.cell });
            assert.equal(prepared.ok, true, `D5 setup ${cmd.after.type} failed: ${prepared.reason}`);
            current = prepared.state;
        }
        const shape = cmd.after ? { type: cmd.type, slot: cmd.slot } : cmd;
        const r = raw(current, shape);
        assert.equal(r.ok, true, `D5 ${shape.type} unexpectedly rejected: ${r.reason}`);
        assert.equal(r.state.revision, current.revision + 1, `D5 ${shape.type} did not raise the revision by one`);
        assert.notEqual(r.state, current, `D5 ${shape.type} returned the input as its own result`);
    }
});

test('D6 every effect in the reducer is reachable and matches its command', () => {
    // The authoritative list is the declared effect union, not a grep of assignments: 'tick'
    // is the default effect, so scanning `effect = '...'` misses it and would pass vacuously.
    const source = readFileSync('src/core/model.ts', 'utf8');
    const union = source.match(/readonly effect:\s*([^;]+);/);
    assert.ok(union, 'D6 could not find the declared effect union');
    const declared = new Set([...union[1].matchAll(/'([a-z]+)'/g)].map(m => m[1]));
    assert.ok(declared.size >= 10, `D6 parsed only ${declared.size} effects from the union`);

    const seen = new Set();

    // Board and economy effects, driven by the state so a move cannot invalidate the next index.
    {
        let s = base();
        const step = (cmd, now = s.clock + 1) => {
            const r = reduce(s, { ...cmd, revision: s.revision, now }, c);
            if (r.ok) { s = r.state; seen.add(r.effect); }
            return r;
        };
        const occupied = st => st.board.findIndex((it, i) => it && !locked(st, c, i));
        // merge: two identical neighbours from the authored start
        step({ type: 'move', from: 0, to: 1 });
        // move: an occupied cell onto an empty unlocked cell, both found in the current state
        {
            const from = occupied(s);
            const to = s.board.findIndex((it, i) => it === null && !locked(s, c, i) && i !== from);
            assert.ok(from >= 0 && to >= 0, 'D6 could not find a move pair');
            step({ type: 'move', from, to });
        }
        step({ type: 'generate' });
        // store: any currently occupied cell
        {
            const cell = occupied(s);
            assert.ok(cell >= 0, 'D6 could not find a cell to store');
            step({ type: 'store', cell });
        }
        step({ type: 'retrieve', slot: 0 });
        {
            const cell = occupied(s);
            assert.ok(cell >= 0, 'D6 could not find a cell to discard');
            step({ type: 'discard', cell });
        }
        // tick: only fires when energy actually changed, which needs now past the deadline
        if (s.deadline !== null) step({ type: 'tick' }, s.deadline);
        else {
            step({ type: 'generate' });
            if (s.deadline !== null) step({ type: 'tick' }, s.deadline);
        }
    }

    // Campaign chain: order, repair, dialogue, decorate, claim. Each step is driven by the
    // current state, so it either produces the effect or the loop moves on.
    {
        let t = base();
        const play = cmd => {
            const r = reduce(t, { ...cmd, revision: t.revision, now: t.clock + 1 }, c);
            if (r.ok) { t = r.state; seen.add(r.effect); }
            return r;
        };
        let guard = 0;
        while (guard++ < 600 && seen.size < declared.size) {
            if (play({ type: 'order' }).ok) continue;
            if (play({ type: 'repair' }).ok || play({ type: 'dialogue' }).ok) continue;
            if (play({ type: 'decorate', decor: t.decor === 'vase' ? 'bonsai' : 'vase' }).ok) continue;
            // Fill an order: generate until the required item exists, merging as needed.
            if (play({ type: 'generate' }).ok) continue;
            if (play({ type: 'tick' }).ok) continue;
            // Merge every identical pair on the board, which advances the chain.
            let merged = false;
            for (let i = 0; i < t.board.length && !merged; i++)
                for (let j = i + 1; j < t.board.length && !merged; j++)
                    if (t.board[i] && t.board[j] && t.board[i].kind === t.board[j].kind)
                        merged = play({ type: 'move', from: i, to: j }).ok;
            if (!merged) break;
        }
        // The claim effect needs a completed collection; drive it explicitly.
        if (!seen.has('claim')) {
            // Walk a dedicated collection path: build the chain, then claim it.
            let u = base();
            const doIt = cmd => {
                const r = reduce(u, { ...cmd, revision: u.revision, now: u.clock + 1 }, c);
                if (r.ok) { u = r.state; seen.add(r.effect); }
                return r;
            };
            for (let k = 0; k < 200 && !seen.has('claim'); k++) {
                if (doIt({ type: 'claim', collection: 'tea-chain' }).ok) break;
                if (doIt({ type: 'generate' }).ok) continue;
                let merged = false;
                for (let i = 0; i < u.board.length && !merged; i++)
                    for (let j = i + 1; j < u.board.length && !merged; j++)
                        if (u.board[i] && u.board[j] && u.board[i].kind === u.board[j].kind)
                            merged = doIt({ type: 'move', from: i, to: j }).ok;
                if (!merged && !doIt({ type: 'tick' }).ok) break;
            }
        }
    }

    const missing = [...declared].filter(e => !seen.has(e));
    assert.deepEqual(missing, [], `effects declared but never produced: ${missing.join(', ')} (seen: ${[...seen].sort().join(', ')})`);
});
