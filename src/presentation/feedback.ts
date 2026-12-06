/** Commit feedback only. No model writes, callbacks, timers, or gameplay state. */
import { locked, type Definition, type Result, type State } from '../core/model.js';
import { reducedMotion } from './motion.js';

export type FeedbackKind = 'spawn' | 'reward' | 'hud' | 'unlock' | 'repair' | 'dialogue';
const effects: Record<FeedbackKind, { frames: Keyframe[]; duration: number }> = {
    spawn: {
        frames: [{ opacity: .3, transform: 'scale(.55) translateY(7px)' }, { opacity: 1, transform: 'scale(1.08)' }, { opacity: 1, transform: 'none' }],
        duration: 240,
    },
    reward: {
        frames: [{ filter: 'brightness(1)' }, { filter: 'brightness(1.16)', boxShadow: 'inset 0 0 28px #ffd875b0' }, { filter: 'brightness(1)', boxShadow: 'inset 0 0 0 transparent' }],
        duration: 420,
    },
    hud: {
        frames: [{ transform: 'scale(1)' }, { transform: 'scale(1.16)', color: '#ffe58d' }, { transform: 'scale(1)' }],
        duration: 330,
    },
    unlock: {
        frames: [{ boxShadow: 'inset 0 0 0 1px #d5a74300' }, { boxShadow: 'inset 0 0 0 3px #d5a743, inset 0 0 18px #ffe6a0' }, { boxShadow: 'inset 0 0 0 1px #d5a74300' }],
        duration: 400,
    },
    repair: {
        // Current scene is already rendered from the authoritative snapshot.
        // Illuminate it without cross-fading an obsolete scene or obscuring controls.
        frames: [{ filter: 'brightness(.88) saturate(.87)' }, { filter: 'brightness(1.14) saturate(1.1)' }, { filter: 'none' }],
        duration: 560,
    },
    dialogue: {
        frames: [{ opacity: .35, transform: 'translateY(5px)' }, { opacity: 1, transform: 'none' }],
        duration: 220,
    },
};

export function playFeedback(element: Element | null, kind: FeedbackKind): void {
    if (!element || reducedMotion() || !element.getClientRects().length) return;
    const effect = effects[kind];
    // Cancel only our presentation animations; never interfere with interaction/focus.
    for (const animation of element.getAnimations()) {
        if (animation.id.startsWith('tea-feedback:')) animation.cancel();
    }
    const animation = element.animate(effect.frames, { duration: effect.duration, easing: 'ease-out', fill: 'none' });
    animation.id = 'tea-feedback:' + kind;
}

type CommittedEffect = Extract<Result, { ok: true }>['effect'];
const cell = (index: number) => document.querySelector(`#board [data-cell="${index}"]`);

export function animateCommitted(previous: State, current: State, effect: CommittedEffect, definition: Definition): void {
    // The caller supplies the immutable result after SavePort commit and projection render.
    if (current.revision !== previous.revision + 1) return;
    if (effect === 'generate') {
        const spawned = current.board.findIndex(item => item?.id === previous.nextId);
        if (spawned >= 0) playFeedback(cell(spawned)?.querySelector('.item-art') ?? null, 'spawn');
    }
    if (effect === 'order' && (current.progress?.orders !== previous.progress?.orders || current.orderDone !== previous.orderDone)) {
        playFeedback(document.querySelector('.order-panel'), 'reward');
    }
    if (current.energy !== previous.energy) playFeedback(document.querySelector('#energy'), 'hud');
    if (current.coins !== previous.coins) playFeedback(document.querySelector('#coins'), 'hud');
    if (effect === 'repair' && current.progress?.repairs !== previous.progress?.repairs) {
        playFeedback(document.querySelector('#room-scene'), 'repair');
        playFeedback(document.querySelector('.story'), 'dialogue');
        let unlocked = false;
        for (const index of definition.blocked) {
            if (locked(previous, definition, index) && !locked(current, definition, index)) {
                unlocked = true;
                playFeedback(cell(index), 'unlock');
            }
        }
        // The board is usually hidden during repair. Give visible, non-blocking
        // feedback on its navigation control; the new cell is rendered immediately.
        if (unlocked) playFeedback(document.querySelector('#tab-board'), 'unlock');
    }
    if (effect === 'dialogue' && current.progress?.line !== previous.progress?.line) {
        playFeedback(document.querySelector('.story'), 'dialogue');
    }
}
