import Phaser from 'phaser';
import { makeTextures, sceneSize, type SceneView } from './scene.js';

export async function mount(container: HTMLElement): Promise<SceneView> {
    const art = await makeTextures();
    const scene = await new Promise<Phaser.Scene>((resolve, reject) => {
        new Phaser.Game({
            type: Phaser.WEBGL,
            parent: container,
            width: sceneSize,
            height: sceneSize,
            transparent: true,
            antialias: true,
            banner: false,
            audio: { noAudio: true },
            input: { keyboard: false, mouse: false, touch: false, gamepad: false },
            scene: {
                create(this: Phaser.Scene) {
                    try {
                        for (const [kind, canvas] of art) this.textures.addCanvas(kind, canvas);
                        resolve(this);
                    } catch (error) {
                        this.game.destroy(true);
                        reject(error);
                    }
                },
            },
        });
    });

    const game = scene.game;
    // The comparison supplies one shared frame clock for all adapters.
    game.loop.sleep();
    const nodes: Phaser.GameObjects.Image[] = [];
    let last = performance.now();

    return {
        backend: 'webgl',
        draw(sprites) {
            for (let index = 0; index < sprites.length; index++) {
                const sprite = sprites[index]!;
                let node = nodes[index];
                if (!node) {
                    node = scene.add.image(sprite.x, sprite.y, sprite.kind);
                    nodes.push(node);
                }
                if (node.texture.key !== sprite.kind) node.setTexture(sprite.kind);
                node.setPosition(sprite.x, sprite.y).setScale(sprite.size / 64);
            }
            while (nodes.length > sprites.length) nodes.pop()!.destroy();
            const now = performance.now();
            game.step(now, now - last);
            last = now;
        },
        destroy() {
            game.destroy(true);
            game.step(last, 0);
        },
    };
}
