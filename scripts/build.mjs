import {execFileSync} from 'node:child_process';
import {rmSync,mkdirSync,copyFileSync} from 'node:fs';
const version=execFileSync('tsc',['--version'],{encoding:'utf8'}).trim();console.log(version);if(version!=='Version 5.8.3')throw Error('Use TypeScript 5.8.3');rmSync('dist',{recursive:true,force:true});mkdirSync('dist');execFileSync('tsc',[],{stdio:'inherit'});for(const file of ['index.html','style.css'])copyFileSync(file,`dist/${file}`);
