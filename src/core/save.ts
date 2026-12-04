import { validateState, type Definition, type State } from './model.js';
// v0 is an explicit synthetic historical fixture, never a guess about a real version.
export function decode(raw: unknown, d: Definition): State { if (typeof raw === 'object' && raw !== null && 'schema' in raw && raw.schema === 0 && 'content' in raw && raw.content === d.version)
    return validateState({ ...raw, schema: 1 }, d); return validateState(raw, d); }
