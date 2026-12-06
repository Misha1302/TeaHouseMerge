// FR-06: the implemented half of generators - one item, exact cost, honest refusal, real weights.
//
// The contract also names a generator "charge" and a "cooldown"; neither exists in this build
// (see docs/workstreams/FR-06-generators-rng.md). They are not tested here because there is
// nothing to test, and adding them would be inventing a mechanic on an unknown reference.

import assert from 'node:assert/strict';
import { test } from 'node:test';

import { initial, reduce } from '../dist/core/model.js';
import { fixture as d } from '../dist/content/fixture.js';

const base = () => initial(d, 1000);
const act = (s, c, now = 1000, def = d) => reduce(s, { ...c, now, revision: s.revision }, def);
const success = r => {
    assert.equal(r.ok, true, JSON.stringify(r));
    return r.state;
};

test('G1/G2 one item and an exact cost; a refused generation changes nothing', () => {
    const s = base();
    const before = s.board.filter(Boolean).length;
    const n = success(act(s, { type: 'generate' }));
    assert.equal(n.board.filter(Boolean).length, before + 1, 'G1 not exactly one item appeared');
    assert.equal(n.energy, s.energy - d.generator.cost, 'G1 the cost was not exactly generator.cost');
    assert.equal(n.coins, s.coins, 'G1 generation touched coins');
    assert.equal(n.rng !== s.rng, true, 'G1 the RNG roll was not recorded');

    // G2: a full board refuses and leaves the same snapshot, RNG included.
    const full = { ...d, initial: d.initial.map((_, i) => (i === 15 ? null : 'leaf')) };
    const fs = initial(full, 1000);
    const refused = act(fs, { type: 'generate' }, 1000, full);
    assert.equal(refused.ok, false);
    assert.equal(refused.reason, 'FULL');
    assert.equal(refused.state, fs, 'G2 a refused generation changed the snapshot');
    assert.equal(refused.state.rng, fs.rng, 'G2 a refused generation spent the RNG');

    // G2: no energy refuses too, and nothing is spent.
    const broke = { ...s, energy: 0 };
    const noEnergy = act(broke, { type: 'generate' });
    assert.equal(noEnergy.ok, false);
    assert.equal(noEnergy.reason, 'ENERGY');
    assert.equal(noEnergy.state, broke);
});

test('G3 the same seed and clock produce the same item', () => {
    const s = base();
    const first = success(act(s, { type: 'generate' }));
    const again = success(act(s, { type: 'generate' }));
    assert.deepEqual(first, again, 'G3 two runs from the same state diverged');
});

test('G4 the loot table weights actually decide the outcome', () => {
    // Dominant weight on the SECOND entry: taking the first entry (weights ignored) yields
    // 'leaf' and fails immediately, while a weighted roll yields 'cup' almost every time.
    const heavy = {
        ...d,
        generator: { ...d.generator, outputs: [{ kind: 'leaf', weight: 1 }, { kind: 'cup', weight: 99 }] },
    };
    let s = initial(heavy, 1000);
    let cups = 0;
    let rolls = 0;
    for (let i = 0; i < 30; i++) {
        const r = act(s, { type: 'generate' }, 1000 + i, heavy);
        if (!r.ok) break;
        s = r.state;
        rolls += 1;
        const spawned = s.board.filter((it, j) => it && !heavy.initial[j]);
        for (const it of spawned) if (it.kind === 'cup') cups += 1;
    }
    assert.ok(rolls > 0, 'G4 no generation happened at all');
    assert.ok(cups > 0, `G4 a 99%-weighted cup never appeared across ${rolls} rolls`);
    // With 99:1 against one in a hundred, seeing zero cups in several rolls means the weight
    // was ignored. Requiring at least one cup is a conservative, stable assertion.
});

