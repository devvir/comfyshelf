// The Manager: the engine's packs, one found in the list and added, the change applied (the engine rebuilt).
import { expect, test } from '@playwright/test';

test.beforeEach(async ({ page }) => {
  page.on('dialog', d => { throw new Error(`native ${d.type()} dialog: ${d.message()}`); });
  page.on('pageerror', e => { throw e; });
  await page.goto('/');
  await expect(page.getByText('28 images')).toBeVisible();
  await page.getByRole('tab', { name: 'Manager' }).click();
});

test('a pack found, added, and applied', async ({ page }) => {
  await expect(page.getByRole('link', { name: 'ComfyUI-Impact-Pack' })).toBeVisible();
  await expect(page.getByText('loaded', { exact: true })).toBeVisible();
  await page.getByPlaceholder("Search ComfyUI-Manager's list").fill('math');
  const row = page.getByRole('row').filter({ hasText: 'ComfyMath' });
  await row.getByRole('button', { name: 'Add' }).click();
  await expect(page.getByText('1 change to apply')).toBeVisible();
  await expect(page.getByText('+ evanspearman/ComfyMath')).toBeVisible();
  await page.getByRole('button', { name: 'Apply 1 change' }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Apply' }).click();
  await expect(page.getByText('1 change to apply')).toBeHidden({ timeout: 10_000 });
  await page.getByRole('button', { name: 'Build log' }).click();
  await expect(page.getByRole('dialog').getByText('#2 done')).toBeVisible();
  await page.keyboard.press('Escape');
  await page.getByRole('row').filter({ hasText: 'ComfyMath' }).first().getByRole('button', { name: 'Remove' }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Remove' }).click();
  await expect(page.getByText('− evanspearman/ComfyMath')).toBeVisible();
});

test('models: the list', async ({ page }) => {
  await page.locator('.mantine-SegmentedControl-label', { hasText: 'Models' }).click();
  await expect(page.getByText('4x UltraSharp')).toBeVisible();
  await expect(page.getByText('upscale_models')).toBeVisible();
});

test('import: a ComfyUI checked, then brought in', async ({ page }) => {
  await page.locator('.mantine-SegmentedControl-label', { hasText: 'Import' }).click();
  const folder = page.getByLabel('ComfyUI folder');
  await folder.fill('/srv/nothing');
  await page.getByRole('button', { name: 'Check' }).click();
  await expect(page.getByText('Not a ComfyUI folder')).toBeVisible();
  await folder.fill('/srv/ComfyUI');
  await page.getByRole('button', { name: 'Check' }).click();
  await expect(page.getByText('340 files, 212G')).toBeVisible();
  await expect(page.getByText('linked (same disk)')).toBeVisible();
  await page.getByRole('radiogroup', { name: 'Models' }).getByText('Use in place').click();
  await page.getByRole('button', { name: 'Bring in' }).click();
  await expect(page.getByText('Brought in')).toBeVisible({ timeout: 10_000 });
  await expect(page.getByText('+ someone/Some-Pack')).toBeVisible();
  await page.getByRole('button', { name: 'Import log' }).click();
  await expect(page.getByRole('dialog').getByText('node packs: 1 added')).toBeVisible();
});
