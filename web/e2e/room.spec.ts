// The queue holds while the disk is almost full (app/room.py), says why, and goes on by itself.
import { expect, test } from './fixtures';

const keep = (request: import('@playwright/test').APIRequestContext, gb: number | null) => request.put('/api/prefs', { data: { key: 'comfy.disk.keep_free', value: gb } });

test('the queue says it waits for disk space, with ways to make room', async ({ page, request }) => {
  try {
    expect((await keep(request, 10000)).ok()).toBe(true);  // more than the disk has: almost full, as far as the queue goes
    await page.goto('/?tab=queue');
    const said = page.locator('[data-held]');
    await expect(said).toHaveText(/waiting for disk space/, { timeout: 15_000 });
    await expect(page.getByRole('contentinfo', { name: 'Status' }).getByRole('button', { name: /Waiting for disk space/ })).toBeVisible();
    await said.hover();
    await expect(page.getByRole('tooltip').filter({ hasText: 'is almost full' })).toBeVisible();
    await page.getByRole('button', { name: 'Free space...' }).click();
    const asked = page.waitForRequest(r => /\/api\/images\?/.test(r.url()) && /trashed=1/.test(r.url()) && /kept=0/.test(r.url()));
    await page.getByRole('menuitem', { name: 'Trash' }).click();
    await asked;
    await page.goBack();
    await expect(said).toBeVisible();
  } finally { await keep(request, null); }
  await expect(page.locator('[data-held]')).toHaveCount(0, { timeout: 15_000 });
});
