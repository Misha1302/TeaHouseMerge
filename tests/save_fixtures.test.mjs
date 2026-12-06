// NFR-07: migrations judged against saves that a real old build actually wrote.
//
// The existing migration test builds its "old" records with definitionAt(), the same function the
// migration itself uses. That is circular: breaking definitionAt (claiming garden-2 already had
// guests) leaves progression.test.mjs at 11 pass. These fixtures are the answer — real records
// from the revisions named in the filenames, migrated by today's decode.
//
// See docs/workstreams/NFR-07-save-durability.md and tests/fixtures/saves/PROVENANCE.md.

import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { test } from 'node:test';

import { decode, definitionAt } from '../dist/core/save.js';
import { campaign as c } from '../dist/content/campaign.js';
import { experience } from '../dist/core/model.js';

const FIXTURES = 'tests/fixtures/saves';
const load = name => JSON.parse(readFileSync(`${FIXTURES}/${name}`, 'utf8'));

// Every fixture is a record written by an older, real build. None of them may lose or invent data.
const CASES = [
    { file: 'garden-2-e90b86f.json', orders: 1, repairs: 0, coins: 12 },
    { file: 'garden-3-early-3af07c9.json', orders: 1, repairs: 0, coins: 12 },
    { file: 'garden-3-repaired-3af07c9.json', orders: 1, repairs: 1, coins: 0 },
];

test('R1 real records from older builds migrate field by field', () => {
    for (const { file, orders, repairs, coins } of CASES) {
        const raw = load(file);
        // The fixture must really be an old version, or it proves nothing about migration.
        assert.notEqual(raw.content, c.version, `${file}: fixture is not an older version`);
        assert.equal(raw.progress.orders, orders, `${file}: fixture changed on disk`);
        assert.equal(raw.coins, coins, `${file}: fixture changed on disk`);

        const migrated = decode(JSON.parse(JSON.stringify(raw)), c);
        assert.equal(migrated.content, c.version, `${file}: did not migrate to the current version`);
        assert.equal(migrated.progress.orders, orders, `${file}: orders changed during migration`);
        assert.equal(migrated.progress.repairs, repairs, `${file}: repairs changed during migration`);
        assert.equal(migrated.coins, coins, `${file}: coins changed during migration`);
        assert.equal(migrated.revision, raw.revision, `${file}: revision changed during migration`);
        assert.equal(migrated.nextId, raw.nextId, `${file}: nextId changed during migration`);
        assert.equal(migrated.rng, raw.rng, `${file}: rng changed during migration`);
        assert.equal(migrated.energy, raw.energy, `${file}: energy changed during migration`);
        assert.deepEqual(migrated.board, raw.board, `${file}: the board changed during migration`);
        // A field the old build never had must not appear as if the player had chosen it.
        assert.equal(Object.hasOwn(migrated, 'decor'), Object.hasOwn(raw, 'decor'),
            `${file}: migration invented or dropped a decoration choice`);
        // The album is derived, never paid out.
        assert.ok(migrated.discovery, `${file}: no discovery album after migration`);
        assert.deepEqual(migrated.discovery.claimed, [], `${file}: migration claimed a collection reward`);
    }
});

test('R3 migration grants no coins and no XP', () => {
    for (const { file, orders } of CASES) {
        const raw = load(file);
        const migrated = decode(JSON.parse(JSON.stringify(raw)), c);
        assert.equal(migrated.coins, raw.coins, `${file}: migration changed coins`);
        const expectedXp = c.campaign.orders.slice(0, orders).reduce((n, o) => n + (o.xp ?? 0), 0)
            + c.campaign.repairs.slice(0, raw.progress.repairs).reduce((n, r) => n + (r.xp ?? 0), 0);
        assert.equal(experience(migrated, c), expectedXp, `${file}: migration granted XP it did not earn`);
    }
});

test('R2 definitionAt matches the real history, not a plausible story', () => {
    // Guests arrived with garden-4 (commit 28e3482). A garden-2 definition that already has them
    // would validate a record against rules it never had.
    assert.equal(definitionAt(c, 'garden-2').campaign.guests, undefined,
        'garden-2 must not have guests: they first shipped in garden-4');
    assert.ok(definitionAt(c, 'garden-4').campaign.guests, 'garden-4 must have guests');
    // The album shipped with garden-3 and is absent from garden-2.
    assert.equal(definitionAt(c, 'garden-2').campaign.collections, undefined,
        'garden-2 must not have collections: they first shipped in garden-3');
    assert.ok(definitionAt(c, 'garden-3').campaign.collections, 'garden-3 must have collections');
    // Progression shipped with garden-5.
    assert.equal(definitionAt(c, 'garden-4').campaign.progression, undefined,
        'garden-4 must not have progression: it first shipped in garden-5');
    assert.ok(definitionAt(c, 'garden-5').campaign.progression, 'garden-5 must have progression');
    // The pantry shipped with garden-2.
    assert.equal(definitionAt(c, 'garden-1').campaign.pantrySlots, undefined,
        'garden-1 must not have a pantry: it first shipped in garden-2');
    assert.ok(definitionAt(c, 'garden-2').campaign.pantrySlots, 'garden-2 must have a pantry');
});

test('R4 a record from an unknown or future version is refused, never guessed', () => {
    // A record must be refused because of its version, not because it happens to be malformed:
    // this shape is valid for garden-1, so a guessing decoder would migrate it happily.
    const raw = load('garden-2-e90b86f.json');
    const garden1Shaped = { ...raw, content: 'garden-1' };
    delete garden1Shaped.pantry;
    delete garden1Shaped.discovery;
    assert.doesNotThrow(() => decode(JSON.parse(JSON.stringify(garden1Shaped)), c),
        'the control record is not migratable at all, so it cannot test version guessing');

    for (const content of ['garden-9', 'not-a-version', '']) {
        assert.throws(() => decode({ ...garden1Shaped, content }, c),
            `a record claiming content ${JSON.stringify(content)} was accepted`);
    }
    assert.throws(() => decode({ ...raw, schema: 7 }, c), 'an unknown schema was accepted');
});

test('the fixtures on disk are the only save records, and each names its source commit', () => {
    const files = readdirSync(FIXTURES).filter(f => f.endsWith('.json')).sort();
    assert.deepEqual(files, CASES.map(x => x.file).sort(), 'fixture set changed without updating the cases');
    const provenance = readFileSync(`${FIXTURES}/PROVENANCE.md`, 'utf8');
    for (const { file } of CASES) {
        assert.ok(provenance.includes(file), `${file}: not documented in PROVENANCE.md`);
    }
});
