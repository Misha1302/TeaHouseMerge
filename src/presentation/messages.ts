// The architectural prototype (`fixture.html`, `spike.html`) is not the game and stays
// Russian-only; it reads the same Russian error keys instead of keeping a second copy, so a
// reworded error cannot drift between the game and the prototype.
import { ui } from './locales.js';

export const errors: Record<string, string> = Object.fromEntries(
    Object.entries(ui.ru)
        .filter(([key]) => key.startsWith('error.'))
        .map(([key, value]) => [key.slice('error.'.length), value]));
