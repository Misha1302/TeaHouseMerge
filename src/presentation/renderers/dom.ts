import { sceneSize, sources, type SceneView } from './scene.js';

export async function mount(container: HTMLElement): Promise<SceneView> {
    await Promise.all(Object.values(sources).map(async source => {
        const image = new Image();
        image.src = source;
        await image.decode();
    }));
    const nodes: HTMLImageElement[] = [];

    return {
        backend: 'dom',
        draw(sprites) {
            for (let index = 0; index < sprites.length; index++) {
                const sprite = sprites[index]!;
                let node = nodes[index];
                if (!node) {
                    node = new Image();
                    node.className = 'spike-sprite';
                    node.alt = '';
                    nodes.push(node);
                    container.append(node);
                }
                if (node.dataset.kind !== sprite.kind) {
                    node.src = sources[sprite.kind]!;
                    node.dataset.kind = sprite.kind;
                }
                const scale = 100 / sceneSize;
                const width = `${sprite.size * scale}%`;
                const left = `${(sprite.x - sprite.size / 2) * scale}%`;
                const top = `${(sprite.y - sprite.size / 2) * scale}%`;
                if (node.style.width !== width) node.style.width = width;
                if (node.style.left !== left) node.style.left = left;
                if (node.style.top !== top) node.style.top = top;
            }
            while (nodes.length > sprites.length) nodes.pop()!.remove();
        },
        destroy() {
            container.replaceChildren();
        },
    };
}
