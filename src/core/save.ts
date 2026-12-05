import { validateState, type Definition, type State } from './model.js';

// v0 is an explicit synthetic historical fixture, never a guess about a real version.
export function decode(raw: unknown, d: Definition): State {
    if (typeof raw === 'object' && raw !== null && 'schema' in raw && 'content' in raw) {
        if (raw.schema === 0 && raw.content === d.version) {
            return validateState({ ...raw, schema: 1 }, d);
        }
        // Garden v2 adds six initially empty pantry slots; existing board and campaign state remain intact.
        if (raw.schema === 1 && raw.content === 'garden-1' && d.version === 'garden-2' && d.campaign?.pantrySlots === 6 && !Object.hasOwn(raw, 'pantry')) {
            return validateState({ ...raw, content: d.version, pantry: Array.from({ length: d.campaign.pantrySlots }, () => null) }, d);
        }
    }
    return validateState(raw, d);
}
