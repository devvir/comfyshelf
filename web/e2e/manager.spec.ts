// The engine's tools (Tools tab): its packs, one found in the list and added, the change applied (the engine rebuilt);
// model downloads; importing a ComfyUI.
import { expect, test } from './fixtures';

test.beforeEach(async ({ page }) => {
  page.on('dialog', d => { throw new Error(`native ${d.type()} dialog: ${d.message()}`); });
  page.on('pageerror', e => { throw e; });
  await page.goto('/');
  await expect(page.getByText('28 images')).toBeVisible();
  await page.getByRole('tab', { name: 'Tools' }).click();
  await page.getByRole('navigation', { name: 'Sections' }).getByText('Node packs').click();
});

test('a pack found, added, and applied', async ({ page }) => {
  await expect(page.getByRole('link', { name: 'ComfyUI-Impact-Pack' })).toBeVisible();
  await expect(page.getByText('loaded', { exact: true })).toBeVisible();
  await page.getByPlaceholder("Search ComfyUI-Manager's list").fill('math');
  const row = page.getByRole('row').filter({ hasText: 'ComfyMath' });
  await row.getByRole('button', { name: 'Add' }).click();
  await page.getByRole('button', { name: 'Apply 1 change' }).click();
  await expect(page.getByRole('dialog').getByText('+ evanspearman/ComfyMath')).toBeVisible();  // what it changes
  await page.getByRole('dialog').getByRole('button', { name: 'Apply' }).click();
  await expect(page.getByRole('button', { name: 'Apply', exact: true })).toBeDisabled({ timeout: 10_000 });
  await page.getByRole('button', { name: 'Build log' }).click();
  await expect(page.getByRole('dialog').getByText('#2 done')).toBeVisible();
  await page.keyboard.press('Escape');
  await page.getByRole('row').filter({ hasText: 'ComfyMath' }).first().getByRole('button', { name: 'Remove' }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Remove' }).click();
  await page.getByRole('button', { name: 'Apply 1 change' }).click();
  await expect(page.getByRole('dialog').getByText('− evanspearman/ComfyMath')).toBeVisible();
  await page.getByRole('dialog').getByRole('button', { name: 'Cancel' }).click();
});

test('models: the list', async ({ page }) => {
  await page.getByRole('navigation', { name: 'Sections' }).getByText('Model downloads').click();
  await expect(page.getByText('4x UltraSharp')).toBeVisible();
  await expect(page.getByText('upscale_models')).toBeVisible();
});

test('import: a ComfyUI checked, then brought in', async ({ page }) => {
  await page.getByRole('navigation', { name: 'Sections' }).getByText('Import').click();
  const folder = page.getByLabel('ComfyUI folder');
  await folder.fill('/srv/nothing');
  await page.getByRole('button', { name: 'Check' }).first().click();
  await expect(page.getByText('This folder does not contain a ComfyUI install.')).toBeVisible();
  await folder.fill('/srv/ComfyUI');
  await page.getByRole('button', { name: 'Check' }).first().click();
  await expect(page.getByText('340 files, 212G · copied, 90G free')).toBeVisible();
  await expect(page.getByText('2210 files, 3.1G · linked, no extra space used')).toBeVisible();
  await page.getByRole('button', { name: 'Import', exact: true }).last().click();
  await expect(page.getByText('Import finished', { exact: true })).toBeVisible({ timeout: 10_000 });  // the header's state
  await expect(page.getByText(/^Import finished. Node packs/)).toBeVisible();  // and the section's
  // its pack, to apply (with what an earlier test left to apply). The engine's list is read again once the import
  // has ended: until then Apply lists the changes from before, so asked again until the pack is among them
  await expect(async () => {
    await page.getByRole('button', { name: /^Apply \d+ changes?$/ }).click();
    try { await expect(page.getByRole('dialog').getByText('+ someone/Some-Pack')).toBeVisible({ timeout: 1_000 }); }
    finally { await page.getByRole('dialog').getByRole('button', { name: 'Cancel' }).click(); }
  }).toPass({ timeout: 15_000 });
  await page.getByRole('button', { name: 'Import log' }).click();
  await expect(page.getByRole('dialog').getByText('node packs: 1 added')).toBeVisible();
});
