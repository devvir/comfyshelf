// A job's side panel, before its image exists: opened from its queued card in the gallery or from its row in the
// Queue; it says where the job is, opens New task for it, and cancels it after asking.
import { expect, test, type APIRequestContext, type Page } from './fixtures';

test.beforeEach(async ({ page, request }) => {
  page.on('dialog', d => { throw new Error(`native ${d.type()} dialog: ${d.message()}`); });
  page.on('pageerror', e => { throw e; });
  await request.put('/api/queue/paused', { data: { paused: true } });
});
test.afterEach(async ({ request }) => {
  const ids = (await (await request.get('/api/queue/ids')).json()).ids;
  if (ids.length) await request.post('/api/queue/cancel', { data: { ids } });
  await request.put('/api/queue/paused', { data: { paused: false } });
});

const panel = (page: Page) => page.getByRole('complementary', { name: 'Details' });
async function queue(request: APIRequestContext, seeds: string) {
  const it = (await (await request.get('/api/images', { params: { limit: 1, meta: 'with' } })).json()).items[0];
  expect((await request.post('/api/gen/submit', { data: { image_id: it.id, seed_mode: 'list', seed_spec: seeds } })).ok()).toBe(true);
}

test("a queued card's side panel: Queued, New task for its job, and Cancel job asks first", async ({ page, request }) => {
  await queue(request, '91001-91002');
  await page.goto('/#tab=gallery');
  await expect(page.getByText('28 images', { exact: true })).toBeVisible();
  await page.getByRole('complementary').first().getByRole('button', { name: /^Queued/ }).click();
  const queued = page.locator('[data-gallery] [data-i][data-queued]');
  await expect(queued).toHaveCount(2);
  await queued.first().click({ position: { x: 24, y: 24 } });
  await expect(panel(page).getByText('Queued', { exact: true })).toBeVisible();
  await panel(page).getByRole('button', { name: 'New task...' }).click();
  const task = page.getByRole('dialog', { name: /New task/ });
  await expect(task).toBeVisible();
  await task.getByRole('button', { name: 'Close', exact: true }).click();
  await panel(page).getByRole('button', { name: 'Cancel job' }).click();
  const ask = page.getByRole('dialog', { name: 'Cancel this job?' });
  await expect(ask.getByText('The job will be cancelled.')).toBeVisible();
  await ask.getByRole('button', { name: 'Keep' }).click();
  await expect(queued).toHaveCount(2);
  await panel(page).getByRole('button', { name: 'Cancel job' }).click();
  await ask.getByRole('button', { name: 'Cancel job' }).click();
  await expect(page.getByText('Job cancelled.')).toBeVisible({ timeout: 15_000 });  // a toast: shown once the server answers
  await expect(queued).toHaveCount(1);
});

test("a waiting job's side panel from its Queue row: its model, sampling and prompt, and Close", async ({ page, request }) => {
  await queue(request, '92001');
  await page.goto('/#tab=queue');
  const row = page.locator('tr[data-job]').first();
  await expect(row).toBeVisible();
  await row.getByRole('button', { name: 'Side panel' }).click();
  await expect(panel(page)).toBeVisible();
  await expect(panel(page).getByRole('button', { name: /Model$/ })).toBeVisible();
  await expect(panel(page).getByText('92001').first()).toBeVisible();
  await expect(panel(page).getByText(/sitting at a small table|walking through an old town/).first()).toBeVisible();
  await panel(page).getByRole('button', { name: 'Close', exact: true }).click();
  await expect(panel(page)).toHaveCount(0);
});
