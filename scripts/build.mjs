import { execFileSync } from 'node:child_process';
import { rmSync, mkdirSync, copyFileSync, cpSync, existsSync } from 'node:fs';
import { build } from 'vite';

const version = execFileSync(process.execPath, ['node_modules/typescript/bin/tsc', '--version'], { encoding: 'utf8' }).trim();
console.log(version);
if (version !== 'Version 5.8.3') throw Error('Use TypeScript 5.8.3');

rmSync('dist', { recursive: true, force: true });
mkdirSync('dist');
execFileSync(process.execPath, ['node_modules/typescript/bin/tsc'], { stdio: 'inherit' });

await build({
    publicDir: false,
    build: {
        emptyOutDir: false,
        rollupOptions: { input: 'renderer.html' },
        chunkSizeWarningLimit: 1600,
    },
});

for (const file of ['index.html', 'style.css', 'fixture.html', 'fixture.css']) copyFileSync(file, `dist/${file}`);
cpSync('public/art', 'dist/art', { recursive: true });
if (existsSync('gallery.html')) copyFileSync('gallery.html', 'dist/gallery.html');
