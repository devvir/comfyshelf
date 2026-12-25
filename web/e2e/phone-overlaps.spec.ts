// On a phone nothing may cover anything: a video's controls, the page buttons, a selection's options, the pictures'
// own buttons. Every view a phone shows is looked at with overlaps() (overlaps.ts), on three screens: a phone held
// upright, a small one, and one held sideways.
import { devices } from '@playwright/test';
import { answered, expect, test, type APIRequestContext, type Page } from './fixtures';
import { overlaps } from './overlaps';

const { defaultBrowserType: _, ...phone } = devices['iPhone 13'];
test.use(phone);
const SCREENS = { upright: [390, 664], small: [360, 560], sideways: [750, 342] } as const;

const card = (page: Page, i = 0) => page.locator('[data-i]').nth(i);
const panel = (page: Page) => page.getByRole('complementary', { name: 'Details' });
const clear = (page: Page, where: string) => expect.poll(() => overlaps(page), { message: where, timeout: 6000 }).toEqual([]);

async function video(request: APIRequestContext) {
  const n = async () => (await (await request.get('/api/images?kind=videos')).json()).total as number;
  if (await n()) return;
  await request.post('/api/test/drop-video?name=cs-71~abababab_00001_.mp4&steps=1&seed=71');
  await expect.poll(n, { timeout: 20_000 }).toBeGreaterThan(0);
}
async function gallery(page: Page, kind = 'images') {
  await page.goto(`/#tab=gallery${kind === 'images' ? '' : `&kind=${kind}`}`);
  await page.reload();
  await expect(card(page)).toBeVisible();
}

/** The panel's buttons are beside the picture, never on it (nor on a video's own controls). */
async function beside(page: Page) {
  const pic = (await panel(page).locator('[data-viewer]').boundingBox())!;
  for (const b of await panel(page).locator('[data-ztools] button, [data-ztools] a, [data-nozoom] button').all()) {
    const r = (await b.boundingBox())!;
    expect(r.y + r.height <= pic.y + 1 || r.y >= pic.y + pic.height - 1, `${await b.getAttribute('aria-label')} lies on the picture`).toBe(true);
  }
}

for (const [name, [width, height]] of Object.entries(SCREENS)) test.describe(`a phone, ${name}`, () => {
  test.use({ viewport: { width, height } });

  test('the gallery: its tools, its pages, and the options of a selection', async ({ page }) => {
    await page.route('**/api/images?*', async r => {  // more than one page listed, whatever the library holds
      const a = await answered(r);
      if (a) await r.fulfill({ response: a.res, json: { ...a.body, total: 1834, pages: 10 } });
    });
    await gallery(page);
    await expect(card(page, 1)).toBeVisible();
    await clear(page, 'the gallery');
    await expect(page.getByRole('button', { name: 'Next page' }).first()).toBeAttached();
    await page.locator('[data-scroll]').evaluate(e => e.scrollTo(0, e.scrollHeight));
    await clear(page, 'its end, with the pages');
    await page.locator('[data-scroll]').evaluate(e => e.scrollTo(0, 0));
    await page.getByRole('button', { name: /^Arrange/ }).tap();
    await clear(page, 'Arrange open');
    await page.getByRole('button', { name: /^Arrange/ }).tap();
    await page.getByRole('button', { name: 'Select', exact: true }).tap();
    await card(page, 0).tap();
    await card(page, 1).tap();
    const bar = page.getByRole('toolbar', { name: 'Selection' });
    await expect(bar).toContainText('2 selected');
    await clear(page, 'two selected');
    await bar.getByRole('button', { name: 'Select all' }).tap();
    await expect(bar.getByText(/on this page are selected/)).toBeVisible();
    await clear(page, 'a page selected, everything offered');
    await page.locator('[data-scroll]').evaluate(e => e.scrollTo(0, e.scrollHeight));
    await clear(page, 'its end, with a selection');
    await bar.getByRole('button', { name: 'Clear selection' }).tap();
    await clear(page, 'nothing selected any more');
  });

  test('the filters', async ({ page }) => {
    await gallery(page);
    await page.getByRole('button', { name: /^Filters/ }).tap();
    await expect(page.getByRole('dialog')).toBeVisible();
    await clear(page, 'the filters');
  });

  for (const kind of ['images', 'videos'] as const) test(`the side panel and full screen: ${kind}`, async ({ page, request }) => {
    if (kind === 'videos') await video(request);
    await gallery(page, kind);
    await card(page).tap();
    await expect(panel(page).locator('[data-main]')).toBeVisible();
    await clear(page, 'the side panel');
    await beside(page);
    await panel(page).getByRole('button', { name: 'Full screen' }).tap();
    await expect(panel(page).getByRole('button', { name: 'Exit full screen' }).first()).toBeVisible();
    await clear(page, 'full screen');
    await beside(page);
  });

  test('a job waiting: the queue, its selection, and its side panel', async ({ page, request }) => {
    await request.put('/api/queue/paused', { data: { paused: true } });
    const it = (await (await request.get('/api/images?limit=1&meta=with')).json()).items[0];
    await request.post('/api/gen/submit', { data: { image_id: it.id, seed_mode: 'list', seed_spec: '51001-51004' } });
    await page.goto('/#tab=queue');
    const rows = page.locator('tr[data-job]');
    await expect(rows).toHaveCount(4);
    await clear(page, 'the queue');
    await page.getByRole('button', { name: 'Select', exact: true }).tap();
    await rows.first().tap();
    await expect(page.getByRole('toolbar', { name: 'Selection' })).toBeVisible();
    await clear(page, 'a job selected');
  });

  test('a task put aside has a place of its own', async ({ page }) => {
    await gallery(page);
    await page.getByRole('banner').getByRole('button', { name: 'New task' }).tap();
    await clear(page, 'what to make');
    await page.keyboard.press('Escape');
    await card(page).tap();
    await panel(page).getByRole('button', { name: 'New task...' }).tap();
    const win = page.getByRole('dialog');
    await expect(win.getByRole('button', { name: 'Put aside' })).toBeVisible();
    await clear(page, 'New task');
    await win.getByRole('button', { name: 'Put aside' }).tap();
    await panel(page).getByRole('button', { name: 'Close', exact: true }).tap();
    await expect(page.getByRole('region', { name: 'Put aside' })).toBeVisible();
    await clear(page, 'the gallery with a task put aside');
  });

  test('the other tabs', async ({ page }) => {
    for (const tab of ['start', 'explore', 'canvas', 'tools', 'library', 'help']) {
      await page.goto(`/#tab=${tab}`);
      await page.waitForTimeout(400);
      await clear(page, tab);
    }
  });
});

test('the check itself: it finds a control under another, a bar over a video\'s controls, and nothing where there is nothing', async ({ page }) => {
  const at = (x: number, y: number, w: number) => `style="position:absolute;left:${x}px;top:${y}px;width:${w}px;height:30px"`;
  await page.setContent(`<button ${at(0, 0, 80)}>One</button><button ${at(100, 0, 80)}>Two</button>`);
  expect(await overlaps(page)).toEqual([]);
  await page.setContent(`<button ${at(0, 0, 80)}>One</button><button ${at(60, 10, 80)}>Two</button>`);
  expect((await overlaps(page)).join()).toContain('button "One" and button "Two" overlap');
  await page.setContent(`<video controls style="display:block;width:300px;height:200px"></video><button ${at(200, 165, 80)}>Reset</button>`);
  expect((await overlaps(page)).join()).toContain('overlap');
});
