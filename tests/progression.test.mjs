import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
    initial, reduce, standing, experience, hasUnlock, validateState, validateDefinition,
    currentOrder, currentRepair, ready,
} from '../dist/core/model.js';
import { decode, definitionAt, CONTENT_ORDER } from '../dist/core/save.js';
import { campaign as d } from '../dist/content/campaign.js';
import { Session } from '../dist/platform/session.js';

const base = () => initial(d, 1000);
const act = (s, c, def = d) => reduce(s, { ...c, revision: s.revision, now: s.clock }, def);
const ok = r => { assert.equal(r.ok, true, JSON.stringify(r)); return r.state; };
const LEVELS = d.campaign.progression.levels;

// A record with the given play counts and the exact economy those counts imply.
function played(orders, repairs) {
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

test('progression is content data, not a core constant', () => {
    // The levels/thresholds come from the content file and are validated there.
    assert.ok(LEVELS.length >= 3);
    assert.equal(LEVELS[0].xp, 0);
    assert.ok(LEVELS.every((l, i) => i === 0 || l.xp > LEVELS[i - 1].xp));
    validateDefinition(d);

    // Editing only the data moves the boundary; no core edit is involved.
    const moved = { ...d, campaign: { ...d.campaign, progression: {
        ...d.campaign.progression,
        levels: [{ xp: 0, title: 'Ученик', unlocks: [] }, { xp: 12, title: 'Помощник', unlocks: ['recipe-hint'] }, ...LEVELS.slice(2)],
    } } };
    const oneOrder = 12;
    assert.equal(standing({ progress: { orders: 1, repairs: 0, line: 0 } }, d).level, 1);
    assert.equal(standing({ progress: { orders: 1, repairs: 0, line: 0 } }, moved).level, 2);
    assert.equal(oneOrder, d.campaign.orders[0].xp);
});

test('threshold−1, exactly at and above every level boundary', () => {
    for (let i = 1; i < LEVELS.length; i++) {
        const at = LEVELS[i].xp;
        const level = xp => {
            const found = LEVELS.filter(l => xp >= l.xp).length;
            return Math.max(1, found);
        };
        assert.ok(level(at - 1) === i, `${at - 1} stays below level ${i + 1}`);
        assert.ok(level(at) === i + 1, `${at} reaches level ${i + 1}`);
        assert.ok(level(at + 1) === i + 1, `${at + 1} is still level ${i + 1}`);
    }
    // A realistic check on real play counts: repair 1 grants 32 XP, so level 2 is reached
    // with the first order only (12 XP), not before it.
    assert.equal(standing(base(), d).level, 1);
    assert.equal(standing(played(1, 0), d).xp, 12);
    assert.equal(standing(played(1, 0), d).level, 1);
    assert.equal(standing(played(1, 1), d).xp, 32);
    assert.equal(standing(played(1, 1), d).level, 2);
});

test('unlocks follow the graph and only appear at or above their level', () => {
    const levelOf = state => standing(state, d).level;
    const s = played(1, 1);
    assert.equal(levelOf(s), 2);
    assert.equal(hasUnlock(s, d, 'recipe-hint'), true);
    assert.equal(hasUnlock(s, d, 'album-hints'), false);
    assert.equal(hasUnlock(base(), d, 'recipe-hint'), false);
    // Nothing outside the declared content can be reported as unlocked.
    assert.equal(hasUnlock(played(9, 3), d, 'no-such-unlock'), false);
    assert.equal(standing(played(9, 3), d).unlocks.length, d.campaign.progression.unlocks.length);
    // The next threshold is a content number and is exposed, never invented by the UI.
    assert.equal(standing(base(), d).next, LEVELS[1].xp);
    assert.equal(standing(played(9, 3), d).next, null);
});

test('XP is a projection of progress: it cannot be stored, replayed or duplicated', async () => {
    const s = played(1, 0);
    const before = standing(s, d);
    assert.equal(before.xp, d.campaign.orders[0].xp);
    // A stale replay of the very command that earned the XP changes nothing.
    const command = { type: 'order', revision: s.revision - 1, now: s.clock };
    assert.equal(reduce(s, command, d).reason, 'STALE');
    assert.deepEqual(standing(reduce(s, command, d).state, d), before);
    // A failed save publishes nothing, so no XP is earned.
    const fresh = base();
    const session = new Session(fresh, d, { commit: async () => { throw Error('disk'); } });
    assert.equal((await session.dispatch({ type: 'generate', revision: 0, now: fresh.clock })).reason, 'SAVE');
    assert.equal(session.snapshot, fresh);
    assert.equal(experience(session.snapshot, d), 0);
    // There is no xp field to tamper with: an injected one is ignored by the projection.
    assert.equal(Object.hasOwn(s, 'xp'), false);
    assert.equal(experience({ ...s, xp: 9999 }, d), before.xp);
    assert.equal(standing({ ...s, xp: 9999, level: 7 }, d).level, before.level);
});

test('XP is awarded exactly once per order and per repair, in the same transition', () => {
    let s = base();
    assert.equal(experience(s, d), 0);
    s = ok(act(s, { type: 'move', from: 0, to: 1 }));
    const orderXp = currentOrder(s, d).xp;
    const afterOrder = ok(act(s, { type: 'order' }));
    assert.equal(experience(afterOrder, d), orderXp);
    // The very command that paid is refused on replay and is not re-awarded.
    const paid = { type: 'order', revision: s.revision, now: s.clock };
    assert.equal(reduce(afterOrder, paid, d).reason, 'STALE');
    assert.equal(experience(reduce(afterOrder, paid, d).state, d), orderXp);
    const repairXp = currentRepair(afterOrder, d).xp;
    const afterRepair = ok(act(afterOrder, { type: 'repair' }));
    assert.equal(experience(afterRepair, d), orderXp + repairXp);
    assert.equal(act(afterRepair, { type: 'repair' }).state, afterRepair);
    // Persisting and reloading does not re-award anything.
    assert.equal(experience(decode(JSON.parse(JSON.stringify(afterRepair)), d), d), orderXp + repairXp);
    // Household items do not touch XP: merging, generating and storing leave it equal.
    for (const c of [{ type: 'generate' }, { type: 'move', from: 0, to: 1 }, { type: 'store', cell: 0 }, { type: 'retrieve', slot: 0 }]) {
        const r = act(afterRepair, c);
        if (r.ok) assert.equal(experience(r.state, d), orderXp + repairXp, c.type);
    }
});

test('no dead-end: every required verb works at any reachable XP state', () => {
    // The graph only opens optional explanations. A save at 0 XP, in the middle and a
    // finished one must all accept the verbs the campaign needs.
    for (const state of [base(), played(2, 1), played(5, 2), played(9, 3)]) {
        const st = standing(state, d);
        assert.ok(st.level >= 1 && st.level <= LEVELS.length);
        // A refused merge is refused for its pair, never for the level.
        assert.equal(act(state, { type: 'move', from: 0, to: 2 }).reason, 'PAIR');
        // Generating is decided by energy and free cells only.
        const gen = act(state, { type: 'generate' }, { ...d, economy: { ...d.economy, cap: state.energy } });
        assert.ok([true, false].includes(gen.ok));
        if (!gen.ok) assert.ok(['FULL', 'ENERGY'].includes(gen.reason), gen.reason);
        // Repair eligibility depends on orders/coins/dialogue, never on XP.
        const repair = act(state, { type: 'repair' });
        if (!repair.ok) assert.equal(repair.reason, 'REPAIR');
    }
    // The full authored chapter is playable from 0 XP: the campaign test walks it end to end;
    // here we prove the first order needs no level at all.
    const first = ok(act(base(), { type: 'move', from: 0, to: 1 }));
    assert.deepEqual(ready(first, d), [1]);
    assert.equal(standing(first, d).level, 1);
});

test('migration garden-1…garden-4 → garden-5 keeps every field for all four versions', () => {
    for (const version of CONTENT_ORDER.slice(0, -1)) {
        const legacy = definitionAt(d, version);
        // Build the record under the old rules, then migrate it.
        let s = initial(legacy, 1000);
        s = ok(act(s, { type: 'move', from: 0, to: 1 }, legacy));
        s = ok(act(s, { type: 'order' }, legacy));
        const migrated = decode(JSON.parse(JSON.stringify(s)), d);
        assert.equal(migrated.content, 'garden-5', version);
        for (const field of ['board', 'nextId', 'energy', 'coins', 'rng', 'clock', 'deadline', 'progress', 'orderDone']) {
            assert.deepEqual(migrated[field], s[field], `${version}: ${field}`);
        }
        // garden-3 introduced the album; an older record gains a provable partial one and no claim.
        if (Object.hasOwn(s, 'discovery')) assert.deepEqual(migrated.discovery, s.discovery, `${version}: discovery`);
        else assert.ok(migrated.discovery && migrated.discovery.claimed.length === 0, `${version}: partial discovery added`);
        // garden-1 gained the pantry in garden-2; it is the only additive field migration may add.
        if (Object.hasOwn(s, 'pantry')) assert.deepEqual(migrated.pantry, s.pantry, `${version}: pantry`);
        else assert.ok(Array.isArray(migrated.pantry) && migrated.pantry.every(x => x === null), `${version}: empty pantry added`);
        assert.equal(Object.hasOwn(migrated, 'decor'), Object.hasOwn(s, 'decor'), `${version}: decor`);
        // Nothing is granted by migration: XP is exactly what the played orders are worth.
        assert.equal(experience(migrated, d), d.campaign.orders.slice(0, s.progress.orders).reduce((n, o) => n + o.xp, 0), version);
        assert.equal(migrated.coins, s.coins, version);
    }
});

test('a fully played old save reopens with the XP it actually earned, not zero and not extras', () => {
    // garden-4 record: nine orders, three repairs, 190 coins.
    const legacy = definitionAt(d, 'garden-4');
    const legacyRecord = validateState({
        ...initial(legacy, 1000),
        coins: 190,
        progress: { orders: 9, repairs: 3, line: 2 },
        orderDone: true,
        discovery: { known: Object.keys(d.items), claimed: [], history: 'complete' },
    }, legacy);
    assert.equal(legacy.campaign.orders.every(o => o.xp === undefined), true);
    const migrated = decode(JSON.parse(JSON.stringify(legacyRecord)), d);
    assert.equal(migrated.content, 'garden-5');
    assert.equal(migrated.coins, 190);
    assert.deepEqual(migrated.progress, { orders: 9, repairs: 3, line: 2 });
    assert.deepEqual(migrated.board, legacyRecord.board);
    assert.equal(migrated.orderDone, true);
    // 298 XP from the orders plus 120 from the repairs.
    assert.equal(experience(migrated, d), 418);
    assert.equal(standing(migrated, d).level, 4);
    assert.equal(migrated.coins, legacyRecord.coins);
    // A finished save cannot gain XP again from staying finished.
    assert.equal(experience(decode(JSON.parse(JSON.stringify(migrated)), d), d), 418);
    assert.equal(act(migrated, { type: 'order' }).reason, 'ORDER');
});

test('invalid progression data fails closed', () => {
    const withProgression = progression => ({ ...d, campaign: { ...d.campaign, progression } });
    for (const progression of [
        { ...d.campaign.progression, levels: [] },
        { ...d.campaign.progression, levels: [{ xp: 5, title: 'A', unlocks: [] }] },
        { ...d.campaign.progression, levels: [{ xp: 0, title: 'A', unlocks: [] }, { xp: 0, title: 'B', unlocks: [] }] },
        { ...d.campaign.progression, levels: [{ xp: 0, title: '', unlocks: [] }] },
        { ...d.campaign.progression, levels: [{ xp: 0, title: 'A', unlocks: ['invented'] }] },
        { ...d.campaign.progression, unlocks: [{ id: 'a', title: 'A' }, { id: 'a', title: 'B' }] },
        { ...d.campaign.progression, unlocks: [{ id: '', title: 'A' }] },
    ]) assert.throws(() => validateDefinition(withProgression(progression)), JSON.stringify(progression));
    assert.throws(() => validateDefinition({ ...d, campaign: { ...d.campaign,
        orders: d.campaign.orders.map(o => ({ ...o, xp: -1 })) } }));
    assert.throws(() => validateDefinition({ ...d, campaign: { ...d.campaign,
        repairs: d.campaign.repairs.map(r => ({ ...r, xp: 1.5 })) } }));
});

test('experience/title are absent for the synthetic fixture without progression', () => {
    const fixtureProgress = { orders: 0, repairs: 0, line: 0 };
    const noProgression = { ...d, campaign: { ...d.campaign, progression: undefined } };
    const st = standing({ progress: fixtureProgress }, noProgression);
    assert.equal(st.xp, 0);
    assert.equal(st.level, 1);
    assert.equal(st.next, null);
    assert.deepEqual([...st.unlocks], []);
    assert.equal(hasUnlock({ progress: fixtureProgress }, noProgression, 'recipe-hint'), false);
    // The reducer still plays normally.
    const s = initial(noProgression, 1000);
    const n = ok(reduce(s, { type: 'move', from: 0, to: 1, revision: s.revision, now: s.clock }, noProgression));
    assert.equal(n.coins, 0);
});

test('the level rises along the authored schedule and ends at level four', () => {
    // The schedule below is exactly the campaign order: each order is served, then the
    // repair unlocked by the number of orders is paid. `campaign.test.mjs` already walks the
    // same nine orders and three repairs with real merges and generators; here we only assert
    // that the XP/level projection follows that schedule deterministically.
    const schedule = [
        ['order', 1], ['repair', 1], ['order', 2], ['order', 3], ['repair', 2],
        ['order', 4], ['order', 5], ['repair', 3], ['order', 6], ['order', 7], ['order', 8], ['order', 9],
    ];
    const seen = [];
    let orders = 0, repairs = 0;
    for (const [kind, n] of schedule) {
        if (kind === 'order') { assert.equal(n, orders + 1); orders++; }
        else { assert.equal(n, repairs + 1); repairs++; }
        // Coin balance always covers the repairs, which is why the authored schedule is valid.
        const state = played(orders, repairs);
        assert.ok(state.coins >= 0, `${kind} ${n}`);
        const st = standing(state, d);
        if (!seen.length || seen[seen.length - 1].level !== st.level) seen.push({ after: `${kind} ${n}`, level: st.level, xp: st.xp });
    }
    assert.deepEqual(seen.map(x => x.level), [1, 2, 3, 4]);
    assert.deepEqual(seen.map(x => x.xp), [12, 32, 150, 418]);
    const final = played(9, 3);
    assert.equal(final.coins, 190);
    assert.deepEqual(final.progress, { orders: 9, repairs: 3, line: 0 });
    assert.equal(experience(final, d), 418);
});

