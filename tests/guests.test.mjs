import { test } from 'node:test';
import assert from 'node:assert/strict';
import { initial, reduce, currentOrder, currentGuest, currentOrderLine, ready, validateDefinition, validateState } from '../dist/core/model.js';
import { decode, definitionAt } from '../dist/core/save.js';
import { campaign as d } from '../dist/content/campaign.js';
import { Session } from '../dist/platform/session.js';

const base = () => initial(d, 1000);
const act = (s, c, def = d) => reduce(s, { ...c, revision: s.revision, now: s.clock }, def);
const ok = r => { assert.equal(r.ok, true, JSON.stringify(r)); return r.state; };

// Build a valid late-campaign record from the content itself. No replaying is needed to
// prove the guest rules; the full nine-order playthrough is covered by campaign.test.mjs.
function late(orders) {
    const repairs = d.campaign.repairs.filter(r => r.afterOrders <= orders).length;
    const coins = d.campaign.orders.slice(0, orders).reduce((n, o) => n + o.reward, 0)
        - d.campaign.repairs.slice(0, repairs).reduce((n, r) => n + r.cost, 0);
    return validateState({
        ...base(),
        coins,
        progress: { orders, repairs, line: 0 },
        orderDone: orders === d.campaign.orders.length,
        discovery: { ...base().discovery, known: Object.keys(d.items) },
    }, d);
}

// Place the requested items on free cells so order eligibility is real, not assumed.
function readyFor(orders) {
    const s = late(orders);
    const order = currentOrder(s, d);
    const board = [...s.board];
    let nextId = s.nextId;
    for (const kind of order.needs) {
        if (board.some(i => i?.kind === kind)) continue;
        const slot = board.findIndex((i, index) => i === null && !d.blocked.includes(index));
        assert.ok(slot >= 0, 'free cell');
        board[slot] = { id: nextId++, kind };
    }
    return validateState({ ...s, board, nextId }, d);
}

test('every guest is declarative: unique name, portrait and an order that names it', () => {
    const guests = d.campaign.guests;
    assert.ok(guests.length >= 5);
    assert.equal(new Set(guests.map(g => g.name)).size, guests.length);
    assert.equal(new Set(guests.map(g => g.portrait)).size, guests.length);
    for (const order of d.campaign.orders) {
        assert.ok(guests.some(g => g.name === order.guest), order.id);
        assert.ok(order.speech && order.reply, order.id);
    }
    // Each request is distinct: no two orders are the same multiset for the same guest.
    const keys = d.campaign.orders.map(o => `${o.guest}|${[...o.needs].sort().join(',')}`);
    assert.equal(new Set(keys).size, keys.length);
});

test('the two added guests are new arrivals, not renames of the existing three', () => {
    const legacy = definitionAt(d, 'garden-3');
    const legacyGuests = new Set(legacy.campaign.orders.map(o => o.guest));
    assert.deepEqual([...legacyGuests].sort(), ['Линь', 'Мэй', 'Хан']);
    const added = d.campaign.orders.slice(6);
    assert.ok(added.length >= 2);
    assert.ok(added.every(o => !legacyGuests.has(o.guest)));
    assert.equal(new Set(added.map(o => o.guest)).size, 2);
});

test('a returning guest continues the earlier request only after it was served', () => {
    const returning = d.campaign.orders.filter(o => o.guest === 'Юнь');
    assert.equal(returning.length, 2);
    const [first, second] = returning;
    assert.ok(d.campaign.orders.indexOf(first) < d.campaign.orders.indexOf(second));
    assert.notDeepEqual([...first.needs].sort(), [...second.needs].sort());
    assert.match(second.speech, /вернулась|обещала/);
    // Both requests must be buildable from the two confirmed generators at issue time.
    const reachable = new Set();
    for (const output of [...d.generator.outputs, ...d.campaign.secondary.outputs]) {
        let kind = output.kind;
        while (kind !== null && !reachable.has(kind)) { reachable.add(kind); kind = d.items[kind]?.next ?? null; }
    }
    for (const need of [...first.needs, ...second.needs]) assert.ok(reachable.has(need), need);
});

test('the guest of the active order is projected with speech and portrait', () => {
    assert.equal(currentOrder(base(), d).id, 'welcome');
    assert.equal(currentGuest(base(), d).name, 'Мэй');
    assert.equal(currentGuest(base(), d).portrait, 'host.webp');
    assert.match(currentOrderLine(base(), d, 'speech'), /чашку чая/);
    const lin = late(3);
    assert.equal(currentOrder(lin, d).guest, 'Линь');
    assert.equal(currentGuest(lin, d).portrait, 'lin.webp');
    const yun = late(6);
    assert.equal(currentOrder(yun, d).guest, 'Юнь');
    assert.equal(currentGuest(yun, d).portrait, 'yun.svg');
    assert.equal(currentGuest(late(7), d).portrait, 'bo.svg');
    assert.equal(currentGuest(late(8), d).portrait, 'yun.svg');
});

test('serving an order consumes only that guest items and pays exactly once', () => {
    const s = readyFor(6);
    const order = currentOrder(s, d);
    assert.equal(order.guest, 'Юнь');
    const before = s.board.map(i => i?.kind ?? null);
    const used = ready(s, d);
    assert.ok(used, 'the requested items are on the board');
    assert.equal(used.length, order.needs.length);
    const n = ok(act(s, { type: 'order' }));
    for (const i of used) assert.equal(n.board[i], null);
    assert.deepEqual(n.board.filter((_, i) => !used.includes(i)).map(i => i?.kind ?? null),
        before.filter((_, i) => !used.includes(i)));
    assert.equal(n.coins, s.coins + order.reward);
    assert.equal(n.progress.orders, s.progress.orders + 1);
    // A replay of the same command cannot pay again.
    assert.equal(reduce(n, { type: 'order', revision: s.revision, now: s.clock }, d).reason, 'STALE');
    assert.equal(act(n, { type: 'order' }).reason, 'ORDER');
    assert.equal(n.coins, s.coins + order.reward);
});

test('an order without its items is refused and changes nothing', () => {
    const s = base();
    // The first guest wants a cup; two leaves are not a cup.
    assert.equal(ready(s, d), null);
    assert.equal(act(s, { type: 'order' }).reason, 'ORDER');
    assert.equal(act(s, { type: 'order' }).state, s);
    // Moving a leaf onto a different kind is not a merge.
    assert.equal(act(s, { type: 'move', from: 0, to: 2 }).state, s);
});

test('a failed save publishes no reward and no guest reaction state', async () => {
    const s = readyFor(6);
    const command = { type: 'order', revision: s.revision, now: s.clock };
    const session = new Session(s, d, { commit: async () => { throw Error('disk'); } });
    assert.equal((await session.dispatch(command)).reason, 'SAVE');
    assert.equal(session.snapshot, s);
    assert.equal(session.snapshot.coins, s.coins);
    assert.equal(currentOrder(session.snapshot, d).guest, 'Юнь');
});

test('a finished six-order garden-3 save reopens with the two new guests and keeps progress', () => {
    const legacy = definitionAt(d, 'garden-3');
    const legacyDone = validateState({
        ...initial(legacy, 1000),
        coins: d.campaign.orders.slice(0, 6).reduce((n, o) => n + o.reward, 0) - d.campaign.repairs.reduce((n, r) => n + r.cost, 0),
        progress: { orders: 6, repairs: 3, line: 0 },
        orderDone: true,
        discovery: { known: Object.keys(d.items), claimed: [], history: 'complete' },
    }, legacy);
    const migrated = decode(JSON.parse(JSON.stringify(legacyDone)), d);
    // Everything the player earned is preserved byte for byte.
    assert.equal(migrated.board.length, legacyDone.board.length);
    assert.deepEqual(migrated.board, legacyDone.board);
    assert.equal(migrated.coins, legacyDone.coins);
    assert.equal(migrated.energy, legacyDone.energy);
    assert.equal(migrated.nextId, legacyDone.nextId);
    assert.equal(migrated.rng, legacyDone.rng);
    assert.deepEqual(migrated.progress, legacyDone.progress);
    assert.deepEqual(migrated.discovery, legacyDone.discovery);
    // The new content becomes available instead of silently staying finished.
    assert.equal(migrated.content, 'garden-5');
    assert.equal(migrated.orderDone, false);
    assert.equal(currentOrder(migrated, d).guest, 'Юнь');
    const continued = act(migrated, { type: 'generate' });
    assert.equal(continued.ok, true);
});

test('the migration never invents history or pays a reward', () => {
    const migrated = decode(JSON.parse(JSON.stringify(initial(definitionAt(d, 'garden-3'), 1000))), d);
    assert.equal(migrated.coins, 0);
    assert.equal(migrated.progress.orders, 0);
    assert.deepEqual(migrated.discovery.claimed, []);
    // A save from before the album existed keeps its explicit partial-history marker.
    const two = decode(JSON.parse(JSON.stringify(initial(definitionAt(d, 'garden-2'), 1000))), d);
    assert.equal(two.discovery.history, 'partial');
    assert.deepEqual(two.discovery.claimed, []);
});

test('guest content is validated: unknown speakers, duplicate names and empty lines fail', () => {
    const withOrder = change => ({ ...d, campaign: { ...d.campaign, orders: d.campaign.orders.map(o => o.id === 'herbs' ? { ...o, ...change } : o) } });
    assert.throws(() => validateDefinition(withOrder({ guest: 'Неизвестный' })));
    assert.throws(() => validateDefinition(withOrder({ speech: '' })));
    assert.throws(() => validateDefinition({ ...d, campaign: { ...d.campaign, guests: [...d.campaign.guests, { id: 'dup', name: 'Мэй', portrait: 'dup.svg' }] } }));
    assert.throws(() => validateDefinition({ ...d, campaign: { ...d.campaign, guests: d.campaign.guests.map((g, i) => i ? g : { ...g, portrait: '../escape.svg' }) } }));
    assert.doesNotThrow(() => validateDefinition(d));
});

test('a completed nine-order save round-trips unchanged', () => {
    const s = late(9);
    assert.equal(currentOrder(s, d), undefined);
    assert.equal(s.orderDone, true);
    assert.equal(s.progress.orders, 9);
    assert.deepEqual(decode(JSON.parse(JSON.stringify(s)), d), s);
});
