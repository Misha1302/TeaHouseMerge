// FR-03 / FR-04 / FR-05 on the board the game actually ships.
//
// tests/core.test.mjs already has a differential oracle, but on a 16-cell fixture with a hard-coded
// chain map. The shipped campaign is 36 cells with three locked corners (29, 34, 35) and a longer
// chain (leaf→cup→pot→tea-tray→tea-set). A fixture oracle cannot notice a new blocked cell or a
// re-shaped chain, so the contract was true but unproven on the real board.
//
// See docs/workstreams/FR-03-04-05-board-and-merge.md.

import assert from 'node:assert/strict';
import { test } from 'node:test';

import { initial, reduce, moveReason, locked, validateState } from '../dist/core/model.js';
import { campaign as c } from '../dist/content/campaign.js';

// The definition is the content, nothing else. The oracle below reads the same content but derives
// its answer independently: it walks the chain from the definition instead of trusting the reducer.
const d = c;
const base = () => initial(d, 1000);
const act = (s, cmd, def = d) => reduce(s, { ...cmd, revision: s.revision, now: s.clock }, def);

// An independent model of one move: board size and locks come from the definition, the merge rule is
// "same kind and the chain has a successor". No reference to model.ts.
function oracle(board, from, to, def = d) {
    const kinds = board.map(x => (x ? x.kind : null));
    const size = def.initial.length;
    if (!Number.isInteger(from) || !Number.isInteger(to)) return { reason: 'CELL', kinds };
    if (from < 0 || to < 0 || from >= size || to >= size || from === to) return { reason: 'CELL', kinds };
    if (def.blocked.includes(from) || def.blocked.includes(to)) return { reason: 'CELL', kinds };
    const a = kinds[from];
    if (a === null) return { reason: 'EMPTY', kinds };
    const b = kinds[to];
    if (b !== null) {
        const next = def.items[a]?.next ?? null;
        if (b !== a || next === null) return { reason: 'PAIR', kinds };
        kinds[to] = next;
    } else {
        kinds[to] = a;
    }
    kinds[from] = null;
    return { reason: null, kinds };
}

test('B1 every one of the 1296 moves on the shipped board agrees with an independent model', () => {
    const s = base();
    const size = s.board.length;
    assert.equal(size, 36, 'the shipped board changed size; this test is about the real 36-cell board');
    let accepted = 0;
    let refused = 0;
    for (let from = 0; from < size; from++) {
        for (let to = 0; to < size; to++) {
            const r = act(s, { type: 'move', from, to });
            const o = oracle(s.board, from, to);
            const where = `${from}->${to}`;
            if (o.reason === null) {
                accepted++;
                assert.equal(r.ok, true, `${where}: independent model allows it, reducer refused with ${r.reason}`);
                assert.equal(r.state.board.map(x => (x ? x.kind : null)).join(','), o.kinds.join(','), `${where}: board differs`);
                assert.equal(r.state.board.length, size, `${where}: board changed size`);
            } else {
                refused++;
                assert.equal(r.ok, false, `${where}: independent model refuses (${o.reason}), reducer accepted`);
                assert.equal(r.reason, o.reason, `${where}: different refusal reason`);
                assert.equal(r.state, s, `${where}: a refused move must not return a new snapshot`);
            }
        }
    }
    // Both halves must actually be exercised, or the loop proves only one branch.
    assert.ok(accepted > 0 && refused > 0, `only one outcome was produced: accepted ${accepted}, refused ${refused}`);
    assert.equal(accepted + refused, size * size);
});

test('B1b a refused move never loses an item or changes an id', () => {
    const s = base();
    const ids = board => board.filter(Boolean).map(x => x.id).sort((x, y) => x - y);
    const count = s.board.filter(Boolean).length;
    for (let from = 0; from < s.board.length; from++) {
        for (let to = 0; to < s.board.length; to++) {
            const r = act(s, { type: 'move', from, to });
            if (r.ok) continue;
            assert.equal(r.state.board.filter(Boolean).length, count, `${from}->${to}: item count changed on refusal`);
            assert.deepEqual(ids(r.state.board), ids(s.board), `${from}->${to}: ids changed on refusal`);
            assert.deepEqual(r.state, s, `${from}->${to}: a refusal must return the same snapshot`);
        }
    }
});

test('B2 the shipped board locks exactly the blocked corners', () => {
    const s = base();
    const lockedNow = [];
    for (let i = 0; i < s.board.length; i++) if (locked(s, d, i)) lockedNow.push(i);
    assert.deepEqual(lockedNow, [...d.blocked], 'locked cells must be exactly the content-blocked cells');
    assert.deepEqual([...d.blocked], [29, 34, 35], 'the shipped campaign blocks 29, 34 and 35');
    // A blocked cell has no item and refuses a move in either direction, for the CELL reason.
    for (const i of d.blocked) {
        assert.equal(s.board[i], null, `blocked cell ${i} must be empty`);
        for (const other of [0, 7, 28]) {
            assert.equal(act(s, { type: 'move', from: i, to: other }).reason, 'CELL', `moving out of ${i} must be CELL`);
            assert.equal(act(s, { type: 'move', from: other, to: i }).reason, 'CELL', `moving into ${i} must be CELL`);
        }
    }
});

test('B3 the chain top does not merge, and every lower tier does', () => {
    // Walk the shipped chain from the root rather than hard-coding it.
    const chain = [];
    let cursor = 'leaf';
    while (cursor !== null) {
        chain.push(cursor);
        cursor = d.items[cursor]?.next ?? null;
    }
    assert.deepEqual(chain, ['leaf', 'cup', 'pot', 'tea-tray', 'tea-set'], 'chain shape changed');

    const top = chain.at(-1);
    const withPair = (kind, at) => {
        const fresh = base();
        const board = fresh.board.map(() => null);
        board[at] = { id: 1, kind };
        board[at + 1] = { id: 2, kind };
        return { ...fresh, board, nextId: 3 };
    };

    // The top tier must refuse: there is no successor to produce.
    const s = withPair(top, 0);
    const refused = act(s, { type: 'move', from: 0, to: 1 });
    assert.equal(refused.ok, false, `two ${top} must not merge`);
    assert.equal(refused.reason, 'PAIR');
    assert.deepEqual(refused.state.board.map(x => (x ? x.kind : null)), [top, top, ...Array(34).fill(null)]);

    // Every tier below the top must merge into its successor.
    for (let i = 0; i < chain.length - 1; i++) {
        const kind = chain[i];
        const merged = act(withPair(kind, 0), { type: 'move', from: 0, to: 1 });
        assert.equal(merged.ok, true, `${kind}+${kind} must merge into ${chain[i + 1]}`);
        assert.deepEqual(merged.state.board[1], { id: 3, kind: chain[i + 1] }, `${kind}: wrong successor`);
        assert.equal(merged.state.board[0], null, `${kind}: the source cell must be emptied`);
        // Exactly one new entity, exactly two consumed.
        validateState(merged.state, d);
    }
});

test('B4 a full board and the borders lose nothing and spend nothing', () => {
    // Fill every non-blocked cell, then ask the reducer to generate: it must refuse and change nothing.
    const full = base();
    const board = full.board.map((it, i) => (it || d.blocked.includes(i) ? it : { id: 1000 + i, kind: 'leaf' }));
    // Item ids must stay below nextId, so the synthetic fill has to declare its own ceiling.
    const state = { ...full, board, nextId: 2000 };
    validateState(state, d);
    const ids = b => b.filter(Boolean).map(x => x.id).sort((x, y) => x - y);

    const r = act(state, { type: 'generate' });
    assert.equal(r.ok, false, 'a full board must refuse to generate');
    assert.equal(r.reason, 'FULL');
    assert.deepEqual(ids(r.state.board), ids(state.board), 'a refused generate must not lose items');
    assert.equal(r.state.energy, state.energy, 'a refused generate must not spend energy');
    assert.equal(r.state.rng, state.rng, 'a refused generate must not advance the rng');

    // Out-of-bounds and negative indexes are refused as CELL and never touch the board.
    for (const bad of [{ from: -1, to: 0 }, { from: 0, to: -1 }, { from: 0, to: 36 }, { from: 36, to: 0 }, { from: 1.5, to: 2 }]) {
        const out = act(state, { type: 'move', ...bad });
        assert.equal(out.ok, false, `${JSON.stringify(bad)} must be refused`);
        assert.equal(out.state, state, `${JSON.stringify(bad)} must not produce a new snapshot`);
    }
});
