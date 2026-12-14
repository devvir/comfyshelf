// A first visit: the Start page. An image made from a prompt (the engine's stand-in makes it), a template opened, the tour.
import { expect, test } from './fixtures';

test.use({ storageState: { cookies: [], origins: [] } });

test.beforeEach(async ({ page }) => {
  page.on('dialog', d => { throw new Error(`native ${d.type()} dialog: ${d.message()}`); });
  page.on('pageerror', e => { throw e; });
  await page.goto('/');
});

test('a first visit starts on Start: a prompt makes an image, and shows how', async ({ page, request }) => {
  await expect(page.getByRole('heading', { name: 'What will you generate?' })).toBeVisible();
  await page.getByLabel('Prompt').fill('a red bicycle');
  await expect(page.locator('input[aria-label="Model"]')).toHaveValue('juggernautXL_ragnarok');
  await page.getByText('Landscape').click();
  const started = page.waitForResponse(r => r.url().endsWith('/api/canvas/run') && r.status() === 200);
  await page.getByRole('button', { name: 'Create' }).click();
  const { prompt_id } = await (await started).json();
  await expect(page.getByText('starting')).toBeVisible();  // the stand-in's queue holds still
  const job = await (await request.get(`/api/queue/${prompt_id}/workflow/job.json`)).json();
  const of = (type: string) => job.nodes.find((n: { type: string }) => n.type === type).widgets_values;
  expect([of('CheckpointLoaderSimple')[0], of('EmptyLatentImage').slice(0, 2)]).toEqual(['juggernautXL_ragnarok.safetensors', [1216, 832]]);
  await request.post('/api/queue/cancel', { data: { ids: [prompt_id] } });
  await page.getByRole('button', { name: "How it's generated" }).click();
  await expect(page.getByRole('tab', { name: 'Canvas' })).toHaveAttribute('aria-selected', 'true');
  await expect(page.locator('.react-flow__node textarea').first()).toBeVisible();
  expect(await page.locator('.react-flow__node textarea').evaluateAll(t => t.map(x => (x as HTMLTextAreaElement).value))).toContain('a red bicycle');
});

test('the tour walks the tabs; the canvas for those who know ComfyUI', async ({ page }) => {
  await page.getByRole('button', { name: 'Show me around' }).click();
  await expect(page.getByRole('dialog', { name: 'Gallery' })).toBeVisible();
  await page.getByRole('button', { name: 'Next' }).click();
  await expect(page.getByRole('dialog', { name: 'Canvas' })).toBeVisible();
  await page.getByRole('button', { name: 'Back', exact: true }).click();
  await page.getByRole('button', { name: 'Skip' }).click();
  await expect(page.getByRole('dialog')).toBeHidden();
  await page.getByRole('button', { name: 'Open the canvas' }).click();
  await expect(page.getByRole('tab', { name: 'Canvas' })).toHaveAttribute('aria-selected', 'true');
  await page.reload();  // where you were, next time
  await expect(page.getByRole('tab', { name: 'Canvas' })).toHaveAttribute('aria-selected', 'true');
});

test('a ComfyUI found on the machine is offered once; brought in from there', async ({ page, request }) => {
  await request.post('/api/manager/import/offer', { data: { offered: false } });
  // opened again (a reload fails when the first load has not finished); on a busy runner the first load may still
  // be going and abort this one: then once more, after it
  await page.goto('/').catch(async () => { await page.waitForLoadState(); await page.goto('/'); });
  const offer = page.getByRole('dialog', { name: 'Import your ComfyUI?' });
  await expect(offer.getByText('340 files, 212G · copied, 90G free')).toBeVisible();
  await offer.getByRole('button', { name: 'Import', exact: true }).click();
  await expect(page.getByRole('navigation', { name: 'Sections' }).getByRole('button', { name: 'Import' })).toHaveAttribute('aria-current', 'page');
  await expect(page.getByText('Import finished')).toBeVisible({ timeout: 10_000 });
  await page.reload();
  await expect(page.getByRole('dialog', { name: 'Import your ComfyUI?' })).toHaveCount(0);  // once
});
