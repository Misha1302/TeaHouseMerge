// Static architecture guard: cheap, deterministic, and honest about being one.
//
// NFR-01 says all mutation goes through the typed reducer, core imports nothing outward, there is
// one store owner and no per-entity polling. This file checks the parts of that contract a static
// scan can actually decide. See docs/workstreams/NFR-01-single-owner.md for what it cannot.
import { readFileSync, readdirSync } from 'node:fs';
import { resolve, dirname, relative } from 'node:path';
import assert from 'node:assert/strict';

const files = readdirSync('src', { recursive: true }).filter(x => /\.tsx?$/.test(x));

// Every syntactic form that can pull another module in: named import, type-only import,
// side-effect import (`import 'x'`), re-export and dynamic import. The side-effect form was the
// blind spot that let `import '../platform/storage.js'` into core unchallenged.
const SPECIFIER = /(?:from\s+|import\s*\(|import\s+)['"]([^'"]+)['"]/g;

// One owner of display-only polling. Anything else is per-entity polling by definition.
const ALLOWED_INTERVALS = ['src/presentation/main.ts'];

for (const name of files) {
    const text = readFileSync('src/' + name, 'utf8');
    const group = name.split('/')[0];

    for (const match of text.matchAll(SPECIFIER)) {
        const path = match[1];
        // A bundler library is allowed in the presentation layer only; everything else must be
        // a relative module so the dependency direction stays visible.
        if (group === 'presentation' && ['react', 'react-dom', 'react-dom/client', 'phaser', 'pixi.js'].includes(path)) continue;
        assert.ok(path.startsWith('.'), `external import ${name}: ${path}`);
        const target = relative(resolve('src'), resolve(dirname('src/' + name), path)).split('/')[0];
        if (group === 'core') assert.equal(target, 'core', `${name}: core may only import core, got ${target}`);
        if (group === 'content') assert.ok(['core', 'content'].includes(target), `${name}: content may import core/content, got ${target}`);
        if (group === 'platform') assert.ok(['core', 'platform'].includes(target), `${name}: platform may import core/platform, got ${target}`);
    }

    if (group === 'core') {
        // The domain must stay pure: no host globals, no wall clock, no ambient randomness.
        assert.doesNotMatch(text, /\b(document|window|indexedDB|localStorage|sessionStorage|fetch)\b|Date\.now\(|Math\.random\(/, name);
    }
    if (group !== 'platform') {
        assert.doesNotMatch(text, /\b(indexedDB)\b/, `${name}: IndexedDB belongs to the platform layer`);
    }
    // NFR-01: one store owner. Web storage is a second store wherever it appears, including
    // inside platform/, which the older check exempted.
    assert.doesNotMatch(text, /\b(localStorage|sessionStorage)\b/, `${name}: web storage is a second store; the save lives in the SavePort`);

    if (group === 'presentation') {
        // Mutation is a reducer's job; the view may read snapshots but never write or reduce them.
        assert.doesNotMatch(text, /\breduce\s*\(|\.snapshot\s*=|\.snapshot\.\w+\s*=/, name);
        // NFR-01: no per-entity polling. Only one display ticker exists and it is listed here.
        if (/\bsetInterval\s*\(/.test(text)) {
            assert.ok(ALLOWED_INTERVALS.includes('src/' + name), `${name}: setInterval outside the allowed display ticker is per-entity polling`);
        }
    }
}

// The allowance must not rot silently: if the ticker disappears, the list above is a lie.
const tickerFiles = files.filter(f => readFileSync('src/' + f, 'utf8').includes('setInterval(')).map(f => 'src/' + f);
assert.deepEqual(tickerFiles.sort(), [...ALLOWED_INTERVALS].sort(), `display ticker list is stale: files with setInterval are ${tickerFiles.join(', ') || 'none'}`);

console.log(`Fitness OK (${files.length} modules); static guard, not a proof of all mutations`);
