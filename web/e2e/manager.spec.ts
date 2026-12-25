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

test('workflows: a missing LoRA is downloaded in the app, from the file itself', async ({ page }) => {
  await page.getByRole('navigation', { name: 'Sections' }).getByText('Workflows').click();
  const row = page.locator('div').filter({ hasText: /^⚠ Rescaled CFG/ }).first();
  await page.route('**/api/manager/downloads', r => r.request().method() === 'POST'
    ? r.fulfill({ json: { id: 'd1', url: 'https://x', folder: 'loras', filename: 'chroma-unlocked-rescaled_cfg_LoRA-rank_16-fp32.safetensors', state: 'downloading', done: 0, total: 0, error: null, started: 0 } })
    : r.continue());
  const sent = page.waitForRequest(r => r.url().endsWith('/api/manager/downloads') && r.method() === 'POST');
  await row.getByRole('button', { name: 'Download', exact: true }).click();
  expect((await sent).postDataJSON()).toMatchObject({ folder: 'loras', filename: 'chroma-unlocked-rescaled_cfg_LoRA-rank_16-fp32.safetensors',
    url: 'https://huggingface.co/silveroxides/Chroma-LoRA-Experiments/resolve/main/chroma-unlocked-rescaled_cfg_LoRA-rank_16-fp32.safetensors' });  // the file, not its page
});

test('downloads: one paused stops where it is, in every list, and goes on when resumed', async ({ page }) => {
  await page.getByRole('navigation', { name: 'Sections' }).getByText('Model downloads').click();
  await page.getByRole('button', { name: 'Download from URL...' }).click();
  const dialog = page.getByRole('dialog', { name: 'Download a model' });
  await dialog.getByLabel('URL').fill('https://huggingface.co/someone/x/resolve/main/slow.safetensors');
  await dialog.getByRole('button', { name: 'Download', exact: true }).click();
  const bar = page.getByRole('contentinfo', { name: 'Status' }).getByRole('button', { name: /Downloads/ });
  await expect(bar).toHaveText('Downloads (1)');
  await bar.click();
  const panel = page.getByRole('dialog').filter({ hasText: 'slow.safetensors' }).last();
  await panel.getByRole('button', { name: 'Pause', exact: true }).click();
  await expect(panel.getByText(/^Paused at/)).toBeVisible();
  await expect(bar).toHaveText('Downloads (1 paused)');
  await expect(page.getByRole('row').filter({ hasText: 'slow.safetensors' }).getByText(/^Paused at/)).toBeVisible();  // Tools' list too
  const at = await panel.getByText(/^Paused at/).textContent();
  await page.waitForTimeout(1200);
  await expect(panel.getByText(/^Paused at/)).toHaveText(at!);  // nothing more comes while paused
  await panel.getByRole('button', { name: 'Resume all' }).click();
  await expect(panel.getByText('Done, in checkpoints')).toBeVisible({ timeout: 15_000 });
});

test('models: the list', async ({ page }) => {
  await page.getByRole('navigation', { name: 'Sections' }).getByText('Model downloads').click();
  await expect(page.getByText('4x UltraSharp')).toBeVisible();
  await expect(page.getByText('upscale_models')).toBeVisible();
});

test('import: another ComfyShelf checked, what it would bring counted per kind, then imported', async ({ page, baseURL, request }) => {
  await request.post('/api/users', { data: { name: 'Ana' } });
  await page.getByRole('navigation', { name: 'Sections' }).getByText('Import').click();
  await page.getByLabel('ComfyShelf address').fill(baseURL!);  // itself: everything it has is here already
  await page.getByRole('button', { name: 'Check' }).nth(1).click();
  await expect(page.getByRole('row').filter({ has: page.getByRole('checkbox', { name: 'Images and videos', exact: true }) })).toContainText('all here', { timeout: 30_000 });  // its database and file lists come over first
  await expect(page.getByRole('checkbox', { name: 'Images and videos', exact: true })).toBeChecked();
  await expect(page.getByRole('checkbox', { name: 'Images and videos in the trash' })).not.toBeChecked();
  await expect(page.getByRole('row').filter({ hasText: 'Users and their spaces' })).toContainText('1, 0 new');
  const all = page.getByRole('checkbox', { name: 'All', exact: true });
  await expect(all).toBeChecked();  // everything there is to import (the trash here has nothing)
  await all.click();  // everything: then nothing
  await expect(page.getByRole('checkbox', { name: 'Images and videos', exact: true })).not.toBeChecked();
  await expect(all).not.toBeChecked();
  await page.getByRole('checkbox', { name: 'Images and videos', exact: true }).click();  // some
  await expect(all).toHaveAttribute('data-indeterminate', 'true');
  await all.click();  // some: then everything there is
  await expect(page.getByRole('checkbox', { name: 'Users and their spaces' })).toBeChecked();
  await expect(all).toBeChecked();
  await page.getByRole('checkbox', { name: 'Users and their spaces' }).click();  // without users: one space for every image
  await expect(page.getByRole('combobox', { name: 'Files go into' })).toHaveValue('root');
  await page.getByRole('button', { name: 'Import', exact: true }).last().click();  // the first: the Sections entry
  await expect(page.getByText('Everything was here already.')).toBeVisible({ timeout: 15_000 });
  await page.getByRole('button', { name: 'Done', exact: true }).click();
  await expect(page.getByRole('checkbox', { name: 'Images and videos', exact: true })).toBeHidden();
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

test('import another ComfyShelf: the ones found on this network fill the address', async ({ page }) => {
  await page.route('**/api/import/nearby', r => r.fulfill({ json: [{ address: 'http://192.168.0.39:8865', name: 'laptop' }] }));
  await page.getByRole('navigation', { name: 'Sections' }).getByText('Import').click();
  const address = page.getByLabel('ComfyShelf address');
  const row = address.locator('xpath=ancestor::*[contains(@class,"mantine-Group-root")][1]/following-sibling::*[1]');
  const before = await row.boundingBox();
  await page.getByRole('button', { name: 'laptop · 192.168.0.39:8865' }).click();
  await expect(address).toHaveValue('http://192.168.0.39:8865');
  await page.route('**/api/import/nearby', r => r.fulfill({ json: [] }));
  await page.getByRole('button', { name: 'Look again' }).click();
  await expect(page.getByText('No other ComfyShelf on this network')).toBeVisible();
  expect((await row.boundingBox())?.y).toBe(before?.y);  // what is below does not move
});
