// The Tools and Library pages: every tool in their lists opens without breaking, the address names the tool open
// (Back returns to the one before), and the Workflows tool lists the families with models and those not installed.
import { expect, menu, test, type Page } from './fixtures';

test.beforeEach(async ({ page }) => {
  page.on('dialog', d => { throw new Error(`native ${d.type()} dialog: ${d.message()}`); });
  page.on('pageerror', e => { throw e; });
  await page.goto('/');
  await menu(page, 'Library');
  await expect(nav(page)).toBeVisible();
});

const nav = (page: Page) => page.getByRole('navigation', { name: 'Sections' });

test('every tool of Library and Tools opens, and none of them breaks', async ({ page }) => {
  for (const at of ['Library', 'Tools']) {
    await menu(page, at);
    const entries = nav(page).locator('button, a');
    const n = await entries.count();
    expect(n).toBeGreaterThan(at === 'Library' ? 5 : 3);
    for (let i = 0; i < n; i++) {
      const entry = entries.nth(i), name = (await entry.textContent())!.trim();
      await entry.click();
      await expect(page.locator('main'), name).toBeVisible();
      await expect(page.getByText('Try again, or reload the page.'), `${name} broke`).toHaveCount(0);
    }
  }
});

test("the tool open is in the address; Back returns to the tool before, a reload keeps it", async ({ page }) => {
  await nav(page).getByText('Workflows', { exact: true }).click();
  await expect(page.getByRole('button', { name: 'Reload' })).toBeVisible();
  const at = page.url();
  await nav(page).getByText('Clean up', { exact: true }).click();
  await expect.poll(() => page.url()).not.toBe(at);
  await page.goBack();
  await expect.poll(() => page.url()).toBe(at);
  await expect(page.getByRole('button', { name: 'Reload' })).toBeVisible();
  await page.reload();
  await expect(page.getByRole('button', { name: 'Reload' })).toBeVisible();
});

test('Workflows: the families with models, each with its workflows; the others under Not installed; Reload reads them again', async ({ page }) => {
  await nav(page).getByText('Workflows', { exact: true }).click();
  const main = page.locator('main');
  const sdxl = main.getByRole('heading', { name: /SDXL/ }).first();
  await expect(sdxl).toBeVisible();
  await expect(sdxl).toContainText(/\d+ models?/);
  await expect(main.getByText('Not installed', { exact: true })).toBeVisible();
  let read = 0;
  await page.route('**/api/workflows*', r => { read++; return r.continue(); });
  await main.getByRole('button', { name: 'Reload' }).click();
  await expect.poll(() => read).toBeGreaterThan(0);
  await expect(sdxl).toBeVisible();
});
