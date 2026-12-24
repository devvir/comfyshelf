// What the page shows when the server refuses or fails a request: the reason in words, where the action was, and
// the page still usable. The server's answer is replaced in the browser (page.route).
import { expect, test, type Page } from './fixtures';

test.beforeEach(async ({ page }) => {
  page.on('dialog', d => { throw new Error(`native ${d.type()} dialog: ${d.message()}`); });
  page.on('pageerror', e => { throw e; });
  await page.goto('/');
  await expect(page.getByText('28 images', { exact: true })).toBeVisible();
});

const cards = (page: Page) => page.locator('[data-gallery] [data-i]');
const refuse = (detail: string, status = 500) => ({ status, contentType: 'application/json', body: JSON.stringify({ detail }) });

test('New task refused by the server: the window stays open with the reason, and Queue can be pressed again', async ({ page, request }) => {
  await request.put('/api/queue/paused', { data: { paused: true } });
  try {
    await cards(page).first().click({ button: 'right' });
    await page.getByRole('menu').first().getByRole('menuitem', { name: 'New task...' }).click();
    const task = page.getByRole('dialog', { name: /New task/ });
    await task.getByLabel('Seeds to use').fill('81001');
    const queue = task.getByRole('button', { name: 'Queue 1 job' });
    await expect(queue).toBeEnabled();
    await page.route('**/api/gen/submit', r => r.fulfill(refuse('The engine has no room for this job.')));
    await queue.click();
    await expect(task.getByText('The engine has no room for this job.')).toBeVisible();
    await expect(task).toBeVisible();
    await page.unroute('**/api/gen/submit');
    await expect(queue).toBeEnabled();
    await queue.click();
    await expect(task.getByText('1 already queued')).toBeVisible({ timeout: 20_000 });  // queued: the plan says so (the toast is gone in a few seconds)
  } finally {
    const ids = (await (await request.get('/api/queue/ids')).json()).ids;
    if (ids.length) await request.post('/api/queue/cancel', { data: { ids } });
    await request.put('/api/queue/paused', { data: { paused: false } });
  }
});

test('restoring refused: the image stays in the trash and the reason is said', async ({ page }) => {
  await cards(page).first().click({ button: 'right' });
  await page.getByRole('menu').first().getByRole('menuitem', { name: 'Move to trash...' }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Move to trash' }).click();
  await expect(page.getByText('27 images', { exact: true })).toBeVisible();
  const side = page.getByRole('complementary').first();
  await side.getByRole('button', { name: /^Trashed/ }).click();
  await side.getByRole('button', { name: /^Kept/ }).click();
  await expect(cards(page)).toHaveCount(1);
  await page.route('**/api/images/restore', r => r.fulfill(refuse('The library folder is read-only.')));
  await cards(page).first().click({ button: 'right' });
  await page.getByRole('menu').first().getByRole('menuitem', { name: 'Restore image' }).click();
  await expect(page.getByText('The library folder is read-only.')).toBeVisible({ timeout: 15_000 });  // a toast: shown once the server answers
  await expect(cards(page)).toHaveCount(1);  // back, as it was
});

test('the gallery failing to read: the cards shown stay and the reason is said, not taken for an empty library', async ({ page }) => {
  await expect(cards(page)).toHaveCount(28);
  await page.route('**/api/images?*', r => r.fulfill(refuse('Try again in a moment.', 503)));
  await page.getByRole('button', { name: /^Sort direction/ }).click();  // the gallery reads again
  await expect(page.getByText('The gallery could not be read. Try again in a moment.')).toBeVisible({ timeout: 20_000 });
  await expect(cards(page)).toHaveCount(28);
  await expect(page.getByText(/^No images yet/)).toHaveCount(0);
});

test('the gallery failing to read on a first visit: nothing to show but why, and Try again reads it again', async ({ browser }) => {
  const use = test.info().project.use;  // a browser that has never shown the gallery: nothing kept to show meanwhile
  const ctx = await browser.newContext({ baseURL: use.baseURL, storageState: use.storageState, viewport: use.viewport });
  const page = await ctx.newPage();
  await page.route('**/api/images?*', r => r.fulfill(refuse('Try again in a moment.', 503)));
  await page.goto('/#tab=gallery');
  await expect(page.getByText('The gallery could not be read. Try again in a moment.')).toBeVisible({ timeout: 20_000 });
  await expect(page.getByText(/^No images yet/)).toHaveCount(0);
  await page.unroute('**/api/images?*');
  await page.getByRole('button', { name: 'Try again' }).click();
  await expect(page.getByText('28 images', { exact: true })).toBeVisible();
  await ctx.close();
});

test("an image's details failing to read: the side panel says why, and Close still closes it", async ({ page }) => {
  await page.route(/\/api\/images\/\d+$/, r => r.fulfill(refuse('The file was not found. Rescan the library.', 404)));
  await cards(page).first().click({ position: { x: 24, y: 24 } });
  const panel = page.getByRole('complementary', { name: 'Details' });
  await expect(panel.getByText('The file was not found. Rescan the library.')).toBeVisible({ timeout: 20_000 });
  await panel.getByRole('button', { name: 'Close', exact: true }).first().click();
  await expect(panel).toHaveCount(0);
});
