import { observedKinds, validateState, type Definition, type State } from './model.js';

// Prior campaign versions are explicitly supported. No unknown discoveries are inferred.
export function decode(raw: unknown, d: Definition): State {
    if (typeof raw === 'object' && raw !== null && 'schema' in raw && 'content' in raw) {
        if (raw.schema === 0 && raw.content === d.version && !d.campaign) {
            return validateState({ ...raw, schema: 1 }, d);
        }
        if (raw.schema === 1 && raw.content === 'garden-1' && d.version === 'garden-2' && d.campaign?.pantrySlots === 6 && !Object.hasOwn(raw, 'pantry')) {
            return validateState({ ...raw, content: d.version, pantry: Array.from({ length: d.campaign.pantrySlots }, () => null) }, d);
        }
        if (raw.schema === 1 && (raw.content === 'garden-1' || raw.content === 'garden-2') && d.version === 'garden-3' && d.campaign?.pantrySlots === 6 && d.campaign.collections && !Object.hasOwn(raw,'discovery')) {
            // Validate legacy semantics before deriving the lower bound of discoveries.
            const { collections: _collections, decorations: _decorations, ...legacyCampaign } = d.campaign;
            const legacyDefinition = { ...d, version: 'garden-2', campaign: legacyCampaign };
            const legacy = decode(raw, legacyDefinition);
            return validateState({ ...legacy, content: d.version, discovery: { known: observedKinds(legacy,d), claimed: [], history: 'partial' } }, d);
        }
    }
    return validateState(raw, d);
}
