import { defineConfig, type Plugin } from 'vite';
import react from '@vitejs/plugin-react';

/** A picture of docs/images/ is images/<name> on the site: copied there as it is (make.mjs), not into the scripts. */
const pictures: Plugin = {
  name: 'site-pictures', enforce: 'pre',
  load(id) { const m = /\/docs\/images\/([^/?]+)\?url/.exec(id); return m ? `export default ${JSON.stringify(`images/${m[1]}`)}` : null; },
};
export default defineConfig(({ isSsrBuild }) => ({
  root: import.meta.dirname, base: './', publicDir: false, plugins: [pictures, react()],
  build: isSsrBuild ? { outDir: '../site-dist/.build', emptyOutDir: true, rollupOptions: { output: { entryFileNames: 'build.mjs' } } }
    : { outDir: '../site-dist', emptyOutDir: true, manifest: true, rollupOptions: { input: { client: `${import.meta.dirname}/client.ts`, markdown: `${import.meta.dirname}/../src/ui/organisms/Markdown.module.css` } } },
  css: { modules: { generateScopedName: '[name]_[local]' } },  // the same names in both builds
}));
