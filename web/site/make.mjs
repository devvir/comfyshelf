// npm run site: the website, whole, in web/site-dist: its script and style, its pages, its pictures.
import { execSync } from 'node:child_process';
import { cpSync, existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const web = join(dirname(fileURLToPath(import.meta.url)), '..'), out = join(web, 'site-dist');
const vite = (more = '') => execSync(`npx vite build -c site/vite.config.ts --logLevel warn ${more}`, { cwd: web, stdio: 'inherit' });
vite();
vite('--ssr build.tsx');
const files = Object.values(JSON.parse(readFileSync(join(out, '.vite/manifest.json'), 'utf8')));
const css = [...new Set(files.flatMap(f => [...(f.css ?? []), ...(f.file.endsWith('.css') ? [f.file] : [])]))], js = files.find(f => f.isEntry && f.name === 'client').file;
const { build } = await import(pathToFileURL(join(out, '.build/build.mjs')));
const pages = build({ css, js });
for (const p of pages) { const at = join(out, p.path); mkdirSync(dirname(at), { recursive: true }); writeFileSync(at, p.html); }
cpSync(join(web, '../docs/images'), join(out, 'images'), { recursive: true });
for (const id of readdirSync(join(web, '../extensions'))) { const at = join(web, '../extensions', id, 'docs/images'); if (existsSync(at)) cpSync(at, join(out, 'images'), { recursive: true }); }
cpSync(join(web, 'public/icons'), join(out, 'icons'), { recursive: true });
writeFileSync(join(out, '.nojekyll'), '');
rmSync(join(out, '.build'), { recursive: true }); rmSync(join(out, '.vite'), { recursive: true });
console.log(`${pages.length} pages in web/site-dist`);
