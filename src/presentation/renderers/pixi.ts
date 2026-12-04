import { Application, Sprite, Texture } from 'pixi.js';
import { makeTextures, sceneSize, type SceneView } from './scene.js';

export async function mount(container: HTMLElement): Promise<SceneView> {
    const art = await makeTextures();
    const app = new Application();
    await app.init({
        width: sceneSize,
        height: sceneSize,
        preference: ['webgl'],
        backgroundAlpha: 0,
        autoStart: false,
        antialias: true,
    });
    container.append(app.canvas);
    const textures = new Map(art.map(([kind, canvas]) => [kind, Texture.from(canvas)]));
    const nodes: Sprite[] = [];

    return {
        backend: 'webgl',
        draw(sprites) {
            for (let index = 0; index < sprites.length; index++) {
                const sprite = sprites[index]!;
                const texture = textures.get(sprite.kind)!;
                let node = nodes[index];
                if (!node) {
                    node = new Sprite(texture);
                    node.anchor.set(0.5);
                    nodes.push(app.stage.addChild(node));
                }
                if (node.texture !== texture) node.texture = texture;
                node.position.set(sprite.x, sprite.y);
                node.scale.set(sprite.size / 64);
            }
            while (nodes.length > sprites.length) nodes.pop()!.destroy();
            app.render();
        },
        destroy() {
            app.destroy({ removeView: true }, { children: true });
            for (const texture of textures.values()) texture.destroy(true);
        },
    };
}
