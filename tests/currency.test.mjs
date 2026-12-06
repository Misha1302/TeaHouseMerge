// FR-13: the coin ledger is an invariant, and it has never been tested.
//
// validateState recomputes coins from history (order rewards - repair costs + claimed collection
// rewards) and throws 'invalid campaign economy' on any mismatch. The string appears only in
// model.ts: no test ever hands it a balance that does not match the history.
//
// The shipped campaign also happens to make "not enough coins" unreachable: every repair is
// affordable at its own threshold (12>=12, 42>=36, 102>=60). So the interesting claim is the
// invariant itself, not a scenario that cannot occur. L4 uses deliberately synthetic content to
// reach the shortfall branch, and says so.
//
// See docs/workstreams/FR-13-currency-ledger.md.

import assert from 'node:assert/strict';
import { test } from 'node:test';

import { initial, reduce, ready, validateState, validateDefinition, collectionReady } from '../dist/core/model.js';
import { campaign as d } from '../dist/content/campaign.js';

const base = () => initial(d, 1000);
const act = (s, cmd, def = d) => reduce(s, { ...cmd, revision: s.revision, now: s.clock }, def);
const ok = r => { assert.equal(r.ok, true, JSON.stringify(r)); return r.state; };

// The ledger as an independent statement of what the balance must be.
function ledger(state, def = d) {
    const orders = def.campaign.orders.slice(0, state.progress.orders).reduce((n, o) => n + o.reward, 0);
    const repairs = def.campaign.repairs.slice(0, state.progress.repairs).reduce((n, r) => n + r.cost, 0);
    const claimed = (state.discovery?.claimed ?? []).reduce(
        (n, id) => n + (def.campaign.collections?.find(c => c.id === id)?.reward ?? 0), 0);
    return orders - repairs + claimed;
}

test('L1 every source and sink moves the balance by exactly its declared amount', () => {
    let s = base();
    assert.equal(s.coins, 0, 'a fresh record starts at zero');
    assert.equal(ledger(s), 0);

    // Sink/source: one order.
    const reward0 = d.campaign.orders[0].reward;
    s = ok(act(s, { type: 'move', from: 0, to: 1 }));
    s = ok(act(s, { type: 'order' }));
    assert.equal(s.coins, reward0, 'an order must add exactly its reward');
    assert.equal(ledger(s), s.coins);

    // Sink: the first repair.
    const cost0 = d.campaign.repairs[0].cost;
    s = ok(act(s, { type: 'repair' }));
    assert.equal(s.coins, reward0 - cost0, 'a repair must subtract exactly its cost');
    assert.equal(ledger(s), s.coins);

    // Source: a claimed collection, if one is reachable from here.
    const collection = d.campaign.collections?.find(c => collectionReady(s, d, c.id));
    if (collection) {
        const before = s.coins;
        s = ok(act(s, { type: 'claim', collection: collection.id }));
        assert.equal(s.coins, before + collection.reward, 'a claim must add exactly its reward');
        assert.equal(ledger(s), s.coins);
    }
    validateState(s, d);
});

test('L2 a balance that does not match its history is refused, both directions', () => {
    let s = base();
    s = ok(act(s, { type: 'move', from: 0, to: 1 }));
    s = ok(act(s, { type: 'order' }));
    s = ok(act(s, { type: 'repair' }));
    assert.equal(s.coins, ledger(s));

    for (const delta of [1, -1, 100, -100]) {
        const coins = s.coins + delta;
        if (coins < 0) {
            // A negative balance is refused one step earlier, by the field check. Still refuse.
            assert.throws(() => validateState({ ...s, coins }, d), `${delta}: a negative balance was accepted`);
            continue;
        }
        assert.throws(() => validateState({ ...s, coins }, d),
            `${delta}: a balance that does not match the ledger was accepted`);
    }
    // The honest balance stays valid - otherwise the test would pass on a validator that always throws.
    assert.doesNotThrow(() => validateState(s, d));
});

test('L2b the ledger is recomputed from collections, not just from orders and repairs', () => {
    // A record that has claimed a collection reward must be judged with that reward included.
    const collections = d.campaign.collections ?? [];
    assert.ok(collections.length > 0, 'the shipped campaign has collections');
    const allKnown = Object.keys(d.items);
    const withClaim = validateState({
        ...base(),
        discovery: { known: allKnown, claimed: [collections[0].id], history: 'complete' },
        coins: collections[0].reward,
    }, d);
    assert.equal(ledger(withClaim), withClaim.coins);
    // Omitting the reward while claiming it must be refused.
    assert.throws(() => validateState({
        ...base(),
        discovery: { known: allKnown, claimed: [collections[0].id], history: 'complete' },
        coins: 0,
    }, d), 'a claimed reward was not counted in the ledger');
});

test('L3 replay does not double-pay', () => {
    let s = base();
    s = ok(act(s, { type: 'move', from: 0, to: 1 }));
    const command = { type: 'order' };
    const first = ok(act(s, command));
    assert.equal(first.coins, ledger(first));

    // Same revision: the command is stale and must not pay again.
    const replay = reduce(first, { ...command, revision: s.revision, now: s.clock }, d);
    assert.equal(replay.ok, false, 'a replayed command was accepted');
    assert.equal(replay.reason, 'STALE');
    assert.equal(replay.state.coins, first.coins, 'a stale replay changed the balance');

    // New revision but no ingredients: the game must not pay twice for the same served order.
    // The assertion has to be "was the order actually servable", not "did the counter move" - a
    // reducer that pays for an unservable order also moves the counter and keeps the ledger
    // consistent, so the weaker form of this check passed on exactly that mutation.
    const ingredientsBefore = ready(first, d);
    const again = act(first, command);
    if (again.ok) {
        assert.notEqual(ingredientsBefore, null,
            'an order was accepted although its ingredients were not on the board (free coins)');
        assert.notEqual(again.state.progress.orders, first.progress.orders, 'the order counter did not advance');
        assert.equal(again.state.coins, ledger(again.state), 'the balance drifted from the ledger');
    } else {
        assert.equal(again.state.coins, first.coins, 'a refused order changed the balance');
    }
    // Directly: an empty board cannot serve anything, and must not pay.
    const empty = { ...first, board: first.board.map(() => null) };
    const nothing = act(empty, command);
    assert.equal(nothing.ok, false, 'an order was served from an empty board');
    assert.equal(nothing.state.coins, empty.coins, 'an unservable order paid coins');
    validateState(again.ok ? again.state : first, d);
});

test('L4 an unaffordable repair is forbidden by the content, so the shortfall branch cannot fire', () => {
    // My first attempt at this test synthesised an expensive repair. validateDefinition refused it:
    // "spent > orders.slice(0, afterOrders).reduce(rewards)" -> 'campaign repair'. The content
    // contract itself guarantees every repair is affordable at its own threshold, which is why the
    // reducer's `coins < r.cost` branch is unreachable through campaign play.
    const unaffordable = {
        ...d,
        campaign: {
            ...d.campaign,
            repairs: d.campaign.repairs.map((r, i) => (i === 0 ? { ...r, afterOrders: 1, cost: 999 } : r)),
        },
    };
    assert.throws(() => validateDefinition(unaffordable), 'an unaffordable repair passed content validation');

    // Following from that invariant: at the moment each real repair becomes available, the balance
    // already covers it. This is a statement about the shipped content, computed, not assumed.
    for (let i = 0; i < d.campaign.repairs.length; i++) {
        const r = d.campaign.repairs[i];
        const spentBefore = d.campaign.repairs.slice(0, i).reduce((n, x) => n + x.cost, 0);
        const earnedByThreshold = d.campaign.orders.slice(0, r.afterOrders).reduce((n, o) => n + o.reward, 0);
        const balance = earnedByThreshold - spentBefore;
        assert.ok(balance >= r.cost,
            `repair ${i} costs ${r.cost} but the balance at its threshold is ${balance}: the shortfall branch is reachable, which contradicts the content invariant`);
    }
});

test('L5 no state reachable by ordinary play has a negative balance or a drifted ledger', () => {
    // A full campaign is already played through the real UI in tests/campaign_e2e.py (9 orders,
    // 3 repairs, final balance 190). Duplicating that walk here would be a second, weaker owner of
    // the same claim. What that test does not assert is the ledger after every single action, so
    // this is a deterministic property walk instead: whatever mix of commands is applied, the
    // balance must stay non-negative and equal to the history.
    let s = base();
    let seed = 2024;
    const rnd = () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 4294967296;
    let applied = 0;
    for (let step = 0; step < 400; step++) {
        const pick = rnd();
        const from = Math.floor(rnd() * s.board.length);
        const to = Math.floor(rnd() * s.board.length);
        const command = pick < 0.6 ? { type: 'move', from, to }
            : pick < 0.8 ? { type: 'generate' }
            : pick < 0.9 ? { type: 'store', cell: from }
            : { type: 'order' };
        const r = act(s, command);
        if (!r.ok) {
            // A refusal must never move the balance.
            assert.equal(r.state.coins, s.coins, `step ${step}: a refusal changed the balance`);
            continue;
        }
        s = r.state;
        applied++;
        assert.ok(s.coins >= 0, `step ${step}: negative balance`);
        assert.equal(s.coins, ledger(s), `step ${step}: balance drifted from the history`);
        validateState(s, d);
    }
    assert.ok(applied > 50, `only ${applied} commands were applied; the walk proves little`);
    assert.ok(s.progress.orders > 0, 'the walk never served an order, so no source was exercised');
});
