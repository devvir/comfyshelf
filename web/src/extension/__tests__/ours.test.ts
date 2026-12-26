// @vitest-environment node
// Our extensions' page code is written as anybody's: it imports React, 'comfyshelf' and its own files, and page.js,
// which is what runs, is what its source builds.
import { readdirSync, readFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { expect, it } from 'vitest';
// @ts-expect-error -- a script, with no types of its own
import { built, withPage } from '../../../scripts/extensions.mjs';

const root = resolve(import.meta.dirname, '../../../../extensions');

for (const id of withPage() as string[]) {
  it(`${id}: only what any extension may import`, () => {
    for (const f of readdirSync(join(root, id, 'page'), { recursive: true }) as string[]) {
      if (!/\.tsx?$/.test(f)) continue;
      for (const [, from] of readFileSync(join(root, id, 'page', f), 'utf8').matchAll(/(?:from|import)\s*\(?\s*'([^']+)'/g)) {
        expect(from === 'react' || from === 'comfyshelf' || (from.startsWith('./') || from.startsWith('../')) && !join(id, 'page', f, '..', from).startsWith('..'),
          `${id}/page/${f} imports ${from}. Import it from 'comfyshelf', adding it there if it is missing.`).toBe(true);
      }
    }
  });
  it(`${id}: page.js is built from its source (npm run extensions)`, async () => expect(readFileSync(join(root, id, 'page.js'), 'utf8')).toBe(await built(id)), 60_000);
}
