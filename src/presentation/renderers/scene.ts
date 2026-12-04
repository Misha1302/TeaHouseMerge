import { fixture } from '../../content/fixture.js';
import type { State } from '../../core/model.js';
import { art } from '../art.js';

export const sceneSize = 400;
export const workload = { sprites: 200, animated: 20, overlays: 10 } as const;

export interface Sprite {
    kind: string;
    x: number;
    y: number;
    size: number;
}

export interface SceneView {
    backend: 'dom' | 'webgl';
    draw(sprites: readonly Sprite[]): void;
    destroy(): void;
}

const kinds = Object.keys(fixture.items);
const svg = Object.fromEntries(Object.entries(art).map(([kind, markup]) => [
    kind,
    markup.replace('<svg ', '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" ')
        .replace(' aria-hidden="true"', ''),
]));
svg.overlay = '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64"><rect x="3" y="21" width="58" height="22" rx="8" fill="#fffcf0" stroke="#74583d" stroke-width="2"/><path d="M17 32h30" stroke="#74583d" stroke-width="2"/></svg>';

export const sources = Object.fromEntries(Object.entries(svg).map(([kind, markup]) => [
    kind, `data:image/svg+xml,${encodeURIComponent(markup)}`,
]));

export async function makeTextures() {
    return Promise.all(Object.entries(sources).map(async ([kind, source]) => {
        const image = new Image();
        image.src = source;
        await image.decode();
        const canvas = document.createElement('canvas');
        canvas.width = canvas.height = 64;
        canvas.getContext('2d')!.drawImage(image, 0, 0);
        return [kind, canvas] as const;
    }));
}

type Merge = { cell: number; started: number };

export function boardSprites(state: State, merge: Merge | null, now: number): Sprite[] {
    const cellSize = sceneSize / fixture.cols;
    return state.board.flatMap((item, index) => {
        if (!item) return [];
        const progress = merge?.cell === index ? Math.min(1, (now - merge.started) / 180) : 1;
        return [{
            kind: item.kind,
            x: (index % fixture.cols + 0.5) * cellSize,
            y: (Math.floor(index / fixture.cols) + 0.42) * cellSize,
            size: 64 * (0.86 + progress * 0.14),
        }];
    });
}

const roomSprites: Sprite[] = Array.from({ length: workload.sprites }, (_, index) => ({
    kind: kinds[index % kinds.length]!,
    x: 16 + (index % 16) * 24 + ((index * 11) % 7),
    y: 30 + Math.floor(index / 16) * 27 + ((index * 5) % 9),
    size: 24 + ((index * 13) % 12),
}));
for (let index = 0; index < workload.overlays; index++) {
    roomSprites.push({ kind: 'overlay', x: 42 + (index % 5) * 79, y: index < 5 ? 43 : 322, size: 44 });
}

export function animateRoom(ms: number, draw: SceneView['draw']) {
    const phase = ms / 320;
    for (let index = 0; index < workload.animated; index++) {
        const sprite = roomSprites[index]!;
        sprite.y = 30 + Math.floor(index / 16) * 27 + ((index * 5) % 9) + Math.sin(phase + index) * 7;
    }
    draw(roomSprites);
}
