// One place decides the effective motion: the player's stored choice plus the system query.
// 'system' follows prefers-reduced-motion; 'reduce' always reduces and never re-enables
// animation against a system request. The attribute drives CSS; JS callers ask reducedMotion().
import type { MotionPreference } from '../platform/preferences.js';
const query = window.matchMedia('(prefers-reduced-motion: reduce)');
let preference: MotionPreference = 'system';
export function reducedMotion(): boolean {
    return preference === 'reduce' || query.matches;
}
export function applyMotion(next: MotionPreference): boolean {
    preference = next;
    const reduced = reducedMotion();
    document.documentElement.dataset.motion = reduced ? 'reduce' : 'full';
    document.documentElement.dataset.motionChoice = next;
    return reduced;
}
export function followSystemMotion(listener: () => void): void {
    query.addEventListener('change', listener);
}
// Set before the first paint so a system request never waits for the preferences record.
applyMotion('system');
