// Sample sound cues for FR-26. Own work: three short WebAudio oscillator phrases, no audio
// files and no network. AUTHOR_DECISION sample set (served order / refusal / new level),
// pending the owner's audio direction in FR-32 — this is not the final sound design.
// Nodes are created only after a real user gesture, and only while sound is enabled.
export type Cue = 'order' | 'error' | 'level' | 'preview';
const CUES: Record<Cue, { notes: number[]; gap: number }> = {
    order: { notes: [660, 880], gap: 0.09 },
    error: { notes: [220, 175], gap: 0.11 },
    level: { notes: [523.25, 659.25, 783.99], gap: 0.1 },
    // Only so a player can hear the setting itself; never part of gameplay feedback.
    preview: { notes: [587.33, 880], gap: 0.1 },
};
export class Signals {
    #context: AudioContext | null = null;
    #master: GainNode | null = null;
    #enabled = false;
    #volume = 0.7;
    get enabled() { return this.#enabled; }
    get unlocked() { return this.#context !== null; }
    configure(enabled: boolean, volume: number) {
        this.#enabled = enabled;
        this.#volume = Math.min(1, Math.max(0, volume / 100));
        // An existing graph follows the slider immediately; nothing is built while muted.
        if (this.#master) this.#master.gain.value = this.#volume;
    }
    // Called from a pointerdown/keydown listener only. Muted players build no audio graph at all.
    unlock(): void {
        if (!this.#enabled) return;
        if (!this.#context) {
            this.#context = new AudioContext();
            this.#master = this.#context.createGain();
            this.#master.gain.value = this.#volume;
            this.#master.connect(this.#context.destination);
        }
        if (this.#context.state === 'suspended') void this.#context.resume();
    }
    play(cue: Cue): boolean {
        const context = this.#context, master = this.#master;
        if (!this.#enabled || !context || !master) return false;
        const { notes, gap } = CUES[cue];
        const now = context.currentTime;
        notes.forEach((frequency, index) => {
            const at = now + index * gap;
            const oscillator = context.createOscillator();
            const envelope = context.createGain();
            oscillator.type = 'sine';
            oscillator.frequency.value = frequency;
            envelope.gain.setValueAtTime(0.0001, at);
            envelope.gain.exponentialRampToValueAtTime(0.22, at + 0.012);
            envelope.gain.exponentialRampToValueAtTime(0.0001, at + 0.12);
            oscillator.connect(envelope).connect(master);
            oscillator.start(at);
            oscillator.stop(at + 0.13);
        });
        return true;
    }
}
