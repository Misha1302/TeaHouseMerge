import { observedKinds, validateState, type Campaign, type Definition, type State } from './model.js';

// Prior campaign versions are explicitly supported. No unknown discoveries are inferred.
// The ladder is garden-1 → garden-2 → garden-3 → garden-4; each step adds only additive
// fields or recomputes a field whose meaning genuinely changed, never inventing history.
export const CONTENT_ORDER = ['garden-1', 'garden-2', 'garden-3', 'garden-4'] as const;
const ORDERS_BEFORE_GUESTS = 6;

// The definition as it existed at a named content version. Migration derives old
// invariants from this, so a legacy record is judged by its own rules, not today's.
export function definitionAt(d: Definition, version: (typeof CONTENT_ORDER)[number]): Definition {
    const campaign = d.campaign;
    if (!campaign) throw Error('campaign required for versioned content');
    const prior = CONTENT_ORDER.indexOf(version);
    const { collections: _c, decorations: _d, pantrySlots: _p, guests: _g, ...rest } = campaign;
    const trimmed: Campaign = {
        ...rest,
        orders: prior <= 2 ? campaign.orders.slice(0, ORDERS_BEFORE_GUESTS) : campaign.orders,
        ...(prior >= 3 && campaign.guests ? { guests: campaign.guests } : {}),
        ...(prior >= 2 && campaign.collections ? { collections: campaign.collections } : {}),
        ...(prior >= 2 && campaign.decorations ? { decorations: campaign.decorations } : {}),
        ...(prior >= 1 && campaign.pantrySlots !== undefined ? { pantrySlots: campaign.pantrySlots } : {}),
    };
    return { ...d, version, campaign: trimmed };
}

export function decode(raw: unknown, d: Definition): State {
    if (typeof raw === 'object' && raw !== null && 'schema' in raw && 'content' in raw) {
        if (raw.schema === 0 && raw.content === d.version && !d.campaign) {
            return validateState({ ...raw, schema: 1 }, d);
        }
        const from = CONTENT_ORDER.indexOf(raw.content as (typeof CONTENT_ORDER)[number]);
        const to = CONTENT_ORDER.indexOf(d.version as (typeof CONTENT_ORDER)[number]);
        if (raw.schema === 1 && from >= 0 && to > from && d.campaign) {
            let state = validateState(raw, definitionAt(d, CONTENT_ORDER[from]!));
            // garden-2 adds an empty pantry in the same CAS record.
            if (from < 1 && d.campaign.pantrySlots !== undefined && !Object.hasOwn(state, 'pantry')) {
                state = validateState({ ...state, content: 'garden-2', pantry: Array.from({ length: d.campaign.pantrySlots }, () => null) }, definitionAt(d, 'garden-2'));
            }
            // garden-3 derives the provable lower bound of discoveries; it fulfils no reward.
            if (from < 2 && d.campaign.collections && !Object.hasOwn(state, 'discovery')) {
                state = validateState({ ...state, content: 'garden-3', discovery: { known: observedKinds(state, d), claimed: [], history: 'partial' } }, definitionAt(d, 'garden-3'));
            }
            // garden-4 appends new guests, so a finished six-order save is no longer finished.
            const orderDone = (state.progress?.orders ?? 0) === d.campaign.orders.length;
            return validateState({ ...state, content: d.version, orderDone }, d);
        }
    }
    return validateState(raw, d);
}
