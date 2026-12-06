import { test } from 'node:test';
import assert from 'node:assert/strict';
import { normalizePreferences, DEFAULT_PREFERENCES } from '../dist/platform/preferences.js';

// Preferences are their own record. The decode is total: every damaged or foreign
// input yields usable values, so a broken settings record can never stop the game.
test('missing or damaged preferences fall back to the documented defaults', () => {
    for (const raw of [undefined, null, 0, 'x', [], { schema: 0 }, { schema: 2, sound: false },
        { sound: 'no', volume: NaN, motion: 'sometimes' }]) {
        assert.deepEqual(normalizePreferences(raw), DEFAULT_PREFERENCES, JSON.stringify(raw));
    }
});

test('valid preferences survive a round trip; ranges and unknown fields are bounded', () => {
    const stored = { schema: 1, sound: false, volume: 45, motion: 'reduce', language: 'en' };
    assert.deepEqual(normalizePreferences(stored), stored);
    assert.deepEqual(normalizePreferences({ ...stored, extra: 'ignored' }), stored);
    assert.equal(normalizePreferences({ ...stored, volume: -20 }).volume, 0);
    assert.equal(normalizePreferences({ ...stored, volume: 250 }).volume, 100);
    assert.equal(normalizePreferences({ ...stored, volume: 44.6 }).volume, 45);
    // A record written before FR-31 has no language field; it opens in Russian, not blank.
    assert.equal(normalizePreferences({ schema: 1, sound: false, volume: 45, motion: 'reduce' }).language, 'ru');
    // An invented or damaged language falls back to Russian instead of an empty interface.
    assert.equal(normalizePreferences({ ...stored, language: 'de' }).language, 'ru');
    assert.equal(normalizePreferences({ ...stored, language: 7 }).language, 'ru');
});

test('defaults are sound on, 70% volume, motion following the system and Russian', () => {
    assert.deepEqual(DEFAULT_PREFERENCES, { schema: 1, sound: true, volume: 70, motion: 'system', language: 'ru' });
    // normalizePreferences returns a copy: a caller cannot mutate the shared default.
    const copy = normalizePreferences(undefined);
    copy.sound = false;
    assert.equal(DEFAULT_PREFERENCES.sound, true);
});
