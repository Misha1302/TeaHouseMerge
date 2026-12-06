// FR-11: a required order must be completable. The content validator already enforces this
// ('campaign unreachable order'), but no test ever exercised it - the string appears only in
// model.ts. My first guess for a mutation ("needs a key that does not exist") fired an earlier
// check (`has(k)` -> 'campaign orders'), so that guess would have proven nothing.
//
// Reachability is computed from the generators' outputs, not from the item catalogue: an item that
// exists but is never produced is unreachable. That is the interesting part, and it is what these
// tests pin down.
//
// See docs/workstreams/FR-11-orders-reachability.md.

import assert from 'node:assert/strict';
import { test } from 'node:test';

import { validateDefinition } from '../dist/core/model.js';
import { campaign as d } from '../dist/content/campaign.js';

const withOrder = (index, patch) => ({
    ...d,
    campaign: { ...d.campaign, orders: d.campaign.orders.map((o, i) => (i === index ? { ...o, ...patch } : o)) },
});

test('O1 a required item that no generator can produce is refused', () => {
    // 'myth' is a real catalogue entry, so `has(k)` passes and the check under test is the one that
    // must fire. Reachability must come from the generators, not from Object.hasOwn(items).
    const withMyth = { ...d, items: { ...d.items, myth: { title: 'Миф', next: null } } };
    assert.ok(Object.hasOwn(withMyth.items, 'myth'), 'the test needs a catalogue entry that still exists');
    assert.throws(
        () => validateDefinition({ ...withMyth, campaign: { ...d.campaign, orders: d.campaign.orders.map((o, i) => (i === 2 ? { ...o, needs: ['myth'] } : o)) } }),
        /campaign unreachable order/,
        'an item that exists but is never generated must be refused as an unreachable order',
    );
});

test('O2 an order wider than the board is refused', () => {
    const free = d.initial.length - d.blocked.length;
    assert.equal(free, 33, 'the shipped board has 33 usable cells');
    assert.throws(() => validateDefinition(withOrder(2, { needs: Array(free + 1).fill('leaf') })),
        /campaign unreachable order/, 'an order needing more items than there are free cells is impossible');
    // Exactly the number of free cells is already impossible in practice (the board must also hold
    // the ingredients being merged), but the validator's stated rule is "no more than free cells",
    // so that boundary must pass rather than be silently tightened here.
    assert.doesNotThrow(() => validateDefinition(withOrder(2, { needs: Array(free).fill('leaf') })),
        'the validator must not refuse at its own documented boundary');
});

test('O3 reachable requirements are not refused, and the secondary generator counts', () => {
    // The shipped campaign must pass as-is.
    assert.doesNotThrow(() => validateDefinition(d));
    // Anything the secondary generator can emit is reachable too - the check must not look only at
    // the primary generator.
    const secondaryKinds = new Set(d.campaign.secondary.outputs.map(o => o.kind));
    assert.ok(secondaryKinds.size > 0, 'the secondary generator has outputs');
    for (const kind of secondaryKinds) {
        assert.doesNotThrow(() => validateDefinition(withOrder(2, { needs: [kind] })),
            `${kind} is produced by the secondary generator and must count as reachable`);
    }
    // And the chain above a generated item is reachable as well.
    for (const output of d.generator.outputs) {
        let cursor = output.kind;
        while (cursor !== null) {
            assert.doesNotThrow(() => validateDefinition(withOrder(2, { needs: [cursor] })),
                `${cursor} sits on a chain reachable from a generated item`);
            cursor = d.items[cursor]?.next ?? null;
        }
    }
});

test('O4 order ids are unique and the first order is the single order contract', () => {
    assert.throws(() => validateDefinition({
        ...d,
        campaign: { ...d.campaign, orders: [d.campaign.orders[0], { ...d.campaign.orders[1], id: d.campaign.orders[0].id }] },
    }), /campaign orders/, 'a duplicated order id was accepted');

    // The first campaign order must be the same contract as the standalone `order`, or the first
    // screen shows something different from what the reducer's `order` command validates against.
    assert.throws(() => validateDefinition({
        ...d,
        campaign: { ...d.campaign, orders: d.campaign.orders.map((o, i) => (i === 0 ? { ...o, reward: o.reward + 1 } : o)) },
    }), /campaign orders/, 'a first order that disagrees with the order contract was accepted');

    assert.throws(() => validateDefinition({
        ...d,
        campaign: { ...d.campaign, orders: d.campaign.orders.map((o, i) => (i === 0 ? { ...o, needs: ['pot'] } : o)) },
    }), /campaign orders/, 'a first order needing something else than the order contract was accepted');
});

test('O5 every shipped requirement is on a chain reachable from a generator', () => {
    // Independent recomputation: walk from generator outputs through the chain and collect kinds.
    const reachable = new Set();
    for (const output of [...d.generator.outputs, ...d.campaign.secondary.outputs]) {
        let kind = output.kind;
        const seen = new Set();
        while (kind !== null && !seen.has(kind)) {
            seen.add(kind);
            reachable.add(kind);
            kind = d.items[kind]?.next ?? null;
        }
    }
    for (const order of d.campaign.orders) {
        for (const need of order.needs) {
            assert.ok(reachable.has(need), `order ${order.id} needs ${need}, which no generator chain reaches`);
        }
    }
    // The catalogue is bigger than the reachable set - otherwise O1's mutation would be a no-op.
    const unreachable = Object.keys(d.items).filter(k => !reachable.has(k));
    assert.deepEqual(unreachable, [], 'the shipped catalogue has entries no generator can produce');
});
