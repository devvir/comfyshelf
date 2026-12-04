// A first visit: the Start page. An image made from a prompt (the engine's stand-in makes it), a template opened, the tour.
import { expect, test } from '@playwright/test';

test.use({ storageState: { cookies: [], origins: [] } });

test.beforeEach(async ({ page }) => {
  page.on('dialog', d => { throw new Error(`native ${d.type()} dialog: ${d.message()}`); });
  page.on('pageerror', e => { throw e; });
  await page.goto('/');
});

test('a first visit starts on Start: a prompt makes an image, and shows how', async ({ page, request }) => {
  await expect(page.getByRole('heading', { name: 'What will you make?' })).toBeVisible();
  await page.getByLabel('Prompt').fill('a red bicycle');
  await expect(page.locator('input[aria-label="Model"]')).toHaveValue('juggernautXL_ragnarok.safetensors');
  await page.getByText('Landscape').click();
  const started = page.waitForResponse(r => r.url().endsWith('/api/canvas/run') && r.status() === 200);
  await page.getByRole('button', { name: 'Create' }).click();
  const { prompt_id } = await (await started).json();
  await expect(page.getByText('starting')).toBeVisible();  // the stand-in's queue holds still
  const job = await (await request.get(`/api/queue/${prompt_id}/workflow/job.json`)).json();
  const of = (type: string) => job.nodes.find((n: { type: string }) => n.type === type).widgets_values;
  expect([of('CheckpointLoaderSimple')[0], of('EmptyLatentImage').slice(0, 2)]).toEqual(['juggernautXL_ragnarok.safetensors', [1216, 832]]);
  await request.post('/api/queue/cancel', { data: { ids: [prompt_id] } });
  await page.getByRole('button', { name: "How it's made" }).click();
  await expect(page.getByRole('tab', { name: 'Canvas' })).toHaveAttribute('aria-selected', 'true');
  await expect(page.locator('.react-flow__node').getByText('a red bicycle')).toBeVisible();
});

test('the tour walks the tabs; the canvas for those who know ComfyUI', async ({ page }) => {
  await page.getByRole('button', { name: 'Show me around' }).click();
  await expect(page.getByRole('dialog', { name: 'Gallery' })).toBeVisible();
  await page.getByRole('button', { name: 'Next' }).click();
  await expect(page.getByRole('dialog', { name: 'Canvas' })).toBeVisible();
  await page.getByRole('button', { name: 'Back' }).click();
  await page.getByRole('button', { name: 'Skip' }).click();
  await expect(page.getByRole('dialog')).toBeHidden();
  await page.getByRole('button', { name: 'I know ComfyUI: the canvas' }).click();
  await expect(page.getByRole('tab', { name: 'Canvas' })).toHaveAttribute('aria-selected', 'true');
  await page.reload();  // where you were, next time
  await expect(page.getByRole('tab', { name: 'Canvas' })).toHaveAttribute('aria-selected', 'true');
});
