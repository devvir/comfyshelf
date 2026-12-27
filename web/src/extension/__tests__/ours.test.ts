// @vitest-environment node
// Our extensions' page code is written as anybody's: it imports React, 'comfyshelf', its own files and packages of its
// own (three, for a 3D view: built into its chunks), never a package the page is made with. page.js, which is what
// runs, is what its source builds.
import { readdirSync, readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { expect, it } from 'vitest';
// @ts-expect-error -- a script, with no types of its own
import { built, current, withPage } from '../../../scripts/extensions.mjs';

const root = resolve(import.meta.dirname, '../../../../extensions');
const pages = Object.keys(JSON.parse(readFileSync(resolve(import.meta.dirname, '../../../package.json'), 'utf8')).dependencies);  // what the page is made with
const ownPackage = (from: string) => /^(@[\w-]+\/)?[a-z][\w.-]*(\/|$)/.test(from) && !pages.some(p => from === p || from.startsWith(p + '/'));

for (const id of withPage() as string[]) {
  it(`${id}: only what any extension may import`, () => {
    for (const f of readdirSync(join(root, id, 'page'), { recursive: true }) as string[]) {
      if (!/\.tsx?$/.test(f)) continue;
      for (const [, from] of readFileSync(join(root, id, 'page', f), 'utf8').matchAll(/(?:from|import)\s*\(?\s*'([^']+)'/g)) {
        expect(from === 'react' || from === 'comfyshelf' || ownPackage(from) || (from.startsWith('./') || from.startsWith('../')) && !join(id, 'page', f, '..', from).startsWith('..'),
          `${id}/page/${f} imports ${from}. Import it from 'comfyshelf', adding it there if it is missing.`).toBe(true);
      }
    }
  });
  it(`${id}: page.js and chunks/ are built from its source (npm run extensions)`, async () => expect(current(id, await built(id))).toBe(true), 60_000);
}
