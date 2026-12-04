import Phaser from 'phaser';
import { makeTextures, sceneSize, type SceneView, type Sprite as SceneSprite } from './scene.js';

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

    // The engine restores its GL resources, but a static board has no running
    // render loop to repaint them. Retain the most recently requested scene.
    let latest: readonly SceneSprite[] = [];
    let lost = false;
    const canvas = game.canvas;
    function onLost(event: Event) {
        event.preventDefault();
        lost = true;
    }
    function onRestored() {
        lost = false;
        draw(latest);
    }
    canvas.addEventListener('webglcontextlost', onLost);
    canvas.addEventListener('webglcontextrestored', onRestored);

    function draw(sprites: readonly SceneSprite[]) {
        latest = sprites;
        if (lost) return;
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
    }

    return {
        backend: 'webgl',
        draw,
        destroy() {
            canvas.removeEventListener('webglcontextlost', onLost);
            canvas.removeEventListener('webglcontextrestored', onRestored);
            game.destroy(true);
            game.step(last, 0);
        },
    };
}
