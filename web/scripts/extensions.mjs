// Builds the page code of our extensions: ../extensions/<id>/page/index.tsx into ../extensions/<id>/page.js, one ES
// module with its styles in it, and what it loads later (import('./Large')) into chunks/. Both are kept with the source:
// an extension is installed as it is, and nothing is built when it is. React and 'comfyshelf' are the page's own (src/extension/run.ts), never copied into it.
//
//   npm run extensions            every one
//   npm run extensions -- trim    these
//   node scripts/extensions.mjs --check    says which page.js is older than its source, and fails if one is
import { existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { build, minifySync } from 'vite';

const web = resolve(dirname(fileURLToPath(import.meta.url)), '..'), root = resolve(web, '../extensions');
const GIVEN = { react: 'React', 'react/jsx-runtime': 'jsx', 'react-dom': 'dom', comfyshelf: 'app' };

const given = {
  name: 'given-by-the-page', enforce: 'pre',
  resolveId: id => id in GIVEN ? `\0given:${id}.cjs` : null,
  load: id => id.startsWith('\0given:') ? `module.exports = window.ComfyShelf.${GIVEN[id.slice(7, -4)]};` : null,
};
// a package one of our extensions brings in its page code (three) is installed here, with the tools that build it: found
// from here, since the extension's own folder has no node_modules
const fromHere = {
  name: 'packages-from-here', enforce: 'pre',
  async resolveId(id, importer) {
    if (!importer || id in GIVEN || /^[./\0]/.test(id) || !importer.startsWith(root)) return null;
    return (await this.resolve(id, join(web, 'index.html'), { skipSelf: true })) ?? null;
  },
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

/** What an extension's page code is built into: { 'page.js': text, 'chunks/Large-1a2b3c.js': text }. */
export async function built(id) {
  const [out] = [await build({
    root: web, configFile: false, logLevel: 'error', mode: 'production', oxc: { jsx: { runtime: 'automatic', development: false } }, plugins: [given, fromHere, styles], publicDir: false,
    css: { modules: { generateScopedName: `${id}_[local]` } },
    resolve: { alias: {} },
    build: { write: false, minify: false, cssMinify: true, target: 'es2023', lib: { entry: join(root, id, 'page/index.tsx'), formats: ['es'], fileName: () => 'page.js' }, rolldownOptions: { output: { chunkFileNames: 'chunks/[name]-[hash].js', minifyInternalExports: false,
      // what two parts share is a part of its own: one that imported page.js would run it again (its address has its version)
      // (a package of others' is a part of its own too: made small below, where the extension's own code stays readable)
      codeSplitting: { groups: [{ name: 'packages', test: /[\\/]node_modules[\\/]/, priority: 2 }, { name: 'shared', minShareCount: 2 }, { name: 'shared', test: /rolldown[/:]runtime/ }] } } } },
  })].flat();
  const parts = Object.fromEntries(out.output.filter(f => f.type === 'chunk').map(f => [f.fileName, f]));
  for (const f of Object.values(parts)) if (!f.isEntry && [...f.imports, ...f.dynamicImports].includes('page.js')) throw new Error(`${id}: ${f.fileName} imports page.js`);
  // a package of others' is made small; the extension's own code stays readable
  const packages = f => f.moduleIds.length && f.moduleIds.every(m => m.includes('/node_modules/'));
  return Object.fromEntries(Object.entries(parts).map(([name, f]) => [name, packages(f) ? minifySync(name, f.code, { module: true }).code : `// Built from page/ (npm run extensions in web/). Change that, not this.\n${f.code}`]));
}
/** Whether what an extension has is what its source builds. */
export function current(id, now) {
  const at = join(root, id, 'chunks'), have = ['page.js', ...(existsSync(at) ? readdirSync(at).map(f => `chunks/${f}`) : [])];
  return have.sort().join() === Object.keys(now).sort().join() && have.every(f => existsSync(join(root, id, f)) && readFileSync(join(root, id, f), 'utf8') === now[f]);
}
export const withPage = () => existsSync(root) ? readdirSync(root).filter(id => existsSync(join(root, id, 'page/index.tsx'))).sort() : [];

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const args = process.argv.slice(2), check = args.includes('--check'), only = args.filter(a => !a.startsWith('-'));
  const old = [];
  for (const id of withPage().filter(id => !only.length || only.includes(id))) {
    const now = await built(id);
    if (current(id, now)) continue;
    if (check) { old.push(id); continue; }
    rmSync(join(root, id, 'chunks'), { recursive: true, force: true });
    for (const [name, text] of Object.entries(now)) { mkdirSync(dirname(join(root, id, name)), { recursive: true }); writeFileSync(join(root, id, name), text); }
    console.log(`extensions/${id}/page.js`);
  }
  if (old.length) { console.error(`page.js is older than its source: ${old.join(', ')}. Run npm run extensions in web/.`); process.exit(1); }
}
