// A job's side panel, before its image exists: opened from its queued card in the gallery or from its row in the
// Queue; it says where the job is, opens New task for it, and cancels it after asking.
import { answered, expect, test, type APIRequestContext, type Page } from './fixtures';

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

test('a job in line shows what it is made from, under Artifacts, before there is a result', async ({ page, request }) => {
  const it = (await (await request.get('/api/images', { params: { limit: 1, meta: 'with' } })).json()).items[0];
  const sent = await (await request.post('/api/enhance', { data: { image_ids: [it.id], kind: 'textures', seed: 7, keep_original: true } })).json();
  expect(sent.sent, JSON.stringify(sent)).toBe(1);
  await page.goto('/#tab=queue');
  const row = page.locator('tr[data-job]').first();
  await row.getByRole('button', { name: 'Side panel' }).click();
  const art = panel(page).locator('[data-artifact]');
  await expect(art).toHaveCount(1);
  await expect(art).toContainText('Before textures');
  await expect.poll(() => art.locator('img').evaluate((e: HTMLImageElement) => e.naturalWidth)).toBeGreaterThan(0);
  await art.click({ button: 'right' });
  await expect(page.getByRole('menu').getByRole('menuitem')).toHaveText(['Show details', 'Open in a new tab', 'Copy hash', 'Copy image']);
  await page.keyboard.press('Escape');
  await art.locator('img').click();  // the image it is made from, in the panel
  await expect(panel(page).getByRole('button', { name: 'Cancel job' })).toHaveCount(0);
  await expect(panel(page).locator('[data-main]')).toBeVisible();
  expect((await request.get(`/api/images/${it.id}`)).ok()).toBe(true);
});

test('a click on the picture a video was made from shows that picture, not Compare', async ({ page, request }) => {
  const it = (await (await request.get('/api/images', { params: { limit: 1, meta: 'with' } })).json()).items[0];
  await page.route(/\/api\/images\?/, async r => {  // the second card is a video, made from the first
    const got = await answered(r); if (!got) return; const { res, body } = got;
    if (body.items?.[1]) body.items[1] = { ...body.items[1], path: 'videos/clip.webm', file: '/clip.webm' };
    await r.fulfill({ response: res, json: body });
  });
  await page.route(/\/api\/images\/\d+$/, async r => {
    const got = await answered(r); if (!got) return; const { res, body } = got;
    await r.fulfill({ response: res, json: body.id === it.id ? body : { ...body, path: 'videos/clip.webm', file: '/clip.webm', artifacts: 1 } });
  });
  await page.route(/\/api\/images\/\d+\/artifacts$/, r => r.fulfill({ json: [
    { id: 55, kind: 'input', label: 'Started from', ord: 1, file: it.file, thumb: it.thumb, width: 64, height: 64, video: false, image: it.id, sha256: 'ab'.repeat(32) }] }));
  await page.goto('/#tab=gallery');
  await page.locator('[data-i]').nth(1).click({ position: { x: 24, y: 24 } });
  const art = panel(page).locator('[data-artifact="55"]');
  await art.click({ button: 'right' });
  await expect(page.getByRole('menuitem', { name: /^Compare/ })).toHaveCount(0);
  await expect(page.getByRole('menuitem', { name: 'Copy hash' })).toBeVisible();
  await page.keyboard.press('Escape');
  await art.locator('img').click();
  await expect(page.getByRole('dialog', { name: 'Compare' })).toHaveCount(0);
  await expect(panel(page).locator('img[data-main]')).toHaveAttribute('src', new RegExp(`/${it.id}\\b`));
});
