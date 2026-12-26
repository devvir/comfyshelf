// Builds the page code of our extensions: ../extensions/<id>/page/index.tsx into ../extensions/<id>/page.js, one ES
// module with its styles in it. page.js is kept with the source: an extension is installed as it is, and nothing is
// built when it is. React and 'comfyshelf' are the page's own (src/extension/run.ts), never copied into it.
//
//   npm run extensions            every one
//   npm run extensions -- trim    these
//   node scripts/extensions.mjs --check    says which page.js is older than its source, and fails if one is
import { existsSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { build } from 'vite';

const web = resolve(dirname(fileURLToPath(import.meta.url)), '..'), root = resolve(web, '../extensions');
const GIVEN = { react: 'React', 'react/jsx-runtime': 'jsx', comfyshelf: 'app' };

const given = {
  name: 'given-by-the-page', enforce: 'pre',
  resolveId: id => id in GIVEN ? `\0given:${id}.cjs` : null,
  load: id => id.startsWith('\0given:') ? `module.exports = window.ComfyShelf.${GIVEN[id.slice(7, -4)]};` : null,
};
// its styles, put in the page by the module itself: page.js is all there is to fetch
const styles = {
  name: 'styles-inside', enforce: 'post',
  generateBundle(_o, bundle) {
    const css = Object.values(bundle).filter(f => f.type === 'asset' && f.fileName.endsWith('.css'));
    if (!css.length) return;
    const text = css.map(f => String(f.source)).join('').trim();
    for (const f of css) delete bundle[f.fileName];
    for (const f of Object.values(bundle)) if (f.type === 'chunk' && f.isEntry) f.code = `document.head.appendChild(Object.assign(document.createElement('style'), { textContent: ${JSON.stringify(text)} }));\n${f.code}`;
  },
};

export async function built(id) {
  const [out] = [await build({
    root: web, configFile: false, logLevel: 'error', mode: 'production', oxc: { jsx: { runtime: 'automatic', development: false } }, plugins: [given, styles], publicDir: false,
    css: { modules: { generateScopedName: `${id}_[local]` } },
    resolve: { alias: {} },
    build: { write: false, minify: false, cssMinify: true, target: 'es2023', lib: { entry: join(root, id, 'page/index.tsx'), formats: ['es'], fileName: () => 'page.js' }, rolldownOptions: { output: { codeSplitting: false } } },
  })].flat();
  return `// Built from page/ (npm run extensions in web/). Change that, not this.\n${out.output.find(f => f.type === 'chunk').code}`;
}
export const withPage = () => existsSync(root) ? readdirSync(root).filter(id => existsSync(join(root, id, 'page/index.tsx'))).sort() : [];

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const args = process.argv.slice(2), check = args.includes('--check'), only = args.filter(a => !a.startsWith('-'));
  const old = [];
  for (const id of withPage().filter(id => !only.length || only.includes(id))) {
    const to = join(root, id, 'page.js'), now = await built(id);
    if (existsSync(to) && readFileSync(to, 'utf8') === now) continue;
    if (check) old.push(id); else { writeFileSync(to, now); console.log(`extensions/${id}/page.js`); }
  }
  if (old.length) { console.error(`page.js is older than its source: ${old.join(', ')}. Run npm run extensions in web/.`); process.exit(1); }
}
