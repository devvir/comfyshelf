// The Update window (features/updates): what is newer than what runs, and updating to exactly that.
import { expect, menu, test, type Page } from './fixtures';

const A = 'a'.repeat(40), B = 'b'.repeat(40);
const found = (over: object = {}) => ({ checked: Date.now() / 1000,
  shelf: { at: '0df8604', date: '2026-12-25', behind: 2, changes: ['Gallery: a second thing', 'A first thing'] },
  comfyui: { now: 'v0.47.1', latest: 'v0.48.0', newer: true },
  packs: [{ url: 'https://github.com/x/One', dir: 'One', now: A, latest: B }, { url: 'https://github.com/x/Two', dir: 'Two', now: A },
    { url: 'https://github.com/x/Gone', dir: 'Gone', now: A, error: 'https://github.com/x/Gone could not be reached.' }], ...over });

async function open(page: Page, answer: () => object = found) {
  await page.route(/\/api\/manager\/updates(\?|$)/, r => r.fulfill({ json: answer() }));
  await page.goto('/');
  await menu(page, 'Update');
  return page.getByRole('dialog', { name: 'Update' });
}

test('what is newer is listed, and the engine is updated to the versions ticked', async ({ page }) => {
  const sent: object[] = [];
  await page.route('**/api/manager/updates/engine', r => { sent.push(r.request().postDataJSON()); return r.fulfill({ json: { ok: true } }); });
  const win = await open(page);
  await expect(win.getByText('2 changes since this version (0df8604, from')).toBeVisible();
  await expect(win.getByText('A first thing')).toBeVisible();
  await expect(win.getByText('v0.47.1 → v0.48.0')).toBeVisible();
  await expect(win.getByText('1 node pack is up to date.')).toBeVisible();
  await expect(win.getByText('https://github.com/x/Gone could not be reached.')).toBeVisible();  // it hides nothing else
  await expect(win.getByRole('row').filter({ hasText: 'One' }).getByRole('link', { name: 'Changes' })).toHaveAttribute('href', `https://github.com/x/One/compare/${A}...${B}`);
  await win.getByRole('checkbox', { name: 'ComfyUI' }).uncheck();
  await win.getByRole('button', { name: 'Update engine' }).click();
  await page.getByRole('dialog', { name: 'Update One of the engine?' }).getByRole('button', { name: 'Update', exact: true }).click();
  await expect.poll(() => sent).toEqual([{ comfyui: null, packs: { 'https://github.com/x/One': B } }]);
  await win.getByRole('checkbox', { name: 'One' }).uncheck();
  await expect(win.getByRole('button', { name: 'Update engine' })).toBeDisabled();  // nothing ticked
});

test('ComfyShelf updated: asked first, and the page then offers to reload into the new version', async ({ page }) => {
  let at = '0df8604';
  let updated = 0;
  await page.route('**/api/manager/updates/shelf', r => { updated++; at = '1234567'; return r.fulfill({ json: { ok: true } }); });
  const win = await open(page, () => found({ shelf: { at, date: '2026-12-25', behind: at === '0df8604' ? 2 : 0, changes: [] } }));
  await win.getByRole('button', { name: 'Update ComfyShelf' }).click();
  const q = page.getByRole('dialog', { name: 'Update ComfyShelf?' });
  await expect(q.getByText(/Waiting jobs stay in the queue/)).toBeVisible();
  await q.getByRole('button', { name: 'Update', exact: true }).click();
  await expect.poll(() => updated).toBe(1);
  await win.getByRole('button', { name: 'Check again' }).click();
  await expect(win.getByText('ComfyShelf was updated. Reload the page to use the new version.')).toBeVisible();
  await expect(win.getByText(/^Up to date. This version is 1234567/)).toBeVisible();
  await expect(win.getByRole('button', { name: 'Update ComfyShelf' })).toBeDisabled();
});
