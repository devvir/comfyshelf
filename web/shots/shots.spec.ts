// One test, one picture of the documentation: docs/images/<name>.webp (tools/screenshots takes them). A test brings the
// page to where the picture is worth taking, then calls shot().
import { devices } from '@playwright/test';
import { expect, test, type APIRequestContext, type Page } from '../e2e/fixtures';

const DIR = process.env.SHOTS_DIR ?? 'test-results-shots';

/** The page as it is once its pictures are in and nothing moves. */
async function shot(page: Page, name: string) {
  await page.mouse.move(0, 0);
  await page.waitForFunction(() => [...document.images].every(i => i.complete));
  await page.waitForTimeout(700);
  await page.screenshot({ path: `${DIR}/${name}.png` });
}

const LABELS: [string, string, string[], number][] = [  // words of a prompt, its collection, its tags, its stars
  ['dawn', 'landscapes/mountains', ['warm', 'mist'], 4], ['alpine lake', 'landscapes/water', ['warm', 'reflection'], 5], ['night sky', 'landscapes/night', ['stars'], 4],
  ['pine forest', 'landscapes/forest', ['mist'], 3], ['dunes', 'landscapes/desert', ['warm'], 5], ['moonlit sea', 'landscapes/water', ['night', 'reflection'], 4],
  ['autumn', 'landscapes/forest', ['warm'], 5], ['snowy', 'landscapes/mountains', ['cold'], 3]];

/** The library as someone who uses it has it: collections, tags and stars; nothing of the machine that takes the pictures. */
test.beforeEach(async ({ page, request }) => {
  const all = (await (await request.get('/api/images?kind=all&limit=100')).json()).items as { id: number; prompt_hash: string }[];
  for (const [words, collection, tags, stars] of LABELS) {
    const found = (await (await request.get('/api/images', { params: { kind: 'all', limit: 100, q: words } })).json()).items as typeof all;
    const prompts = [...new Set(found.map(x => x.prompt_hash).filter(Boolean))];
    await request.put('/api/attributes/collection/values', { data: { prompts, value: collection } });
    await request.put('/api/attributes/tags/values', { data: { prompts, value: tags } });
    await request.post('/api/images/rate', { data: { ids: found.filter((_, i) => i % 3 !== 2).map(x => x.id), stars } });
  }
  await request.put('/api/prefs', { data: { key: 'comfy.machine.load', value: false } });  // (figures that change from picture to picture)
  await page.route('**/api/machine/disks', r => r.fulfill({ json: [{ holds: ['Output', 'Models'], total: 2e12, free: 1.2e12 }] }));
});

const cards = (page: Page) => page.locator('[data-i]');
async function gallery(page: Page) {
  await page.goto('/#tab=gallery');
  await expect(cards(page).first()).toBeVisible();
}
const images = async (request: APIRequestContext, kind = 'images') => (await (await request.get(`/api/images?kind=${kind}&limit=100`)).json()).items as { id: number }[];

/** Jobs in line, from a few pictures; the first of them running. */
async function jobs(request: APIRequestContext) {
  await request.put('/api/queue/paused', { data: { paused: true } });
  const all = await images(request);
  for (const [i, at] of [3, 9, 14, 22, 27].entries())
    await request.post('/api/gen/submit', { data: { image_id: all[at].id, seed_mode: 'list', seed_spec: `${7000 + i * 100}-${7000 + i * 100 + 1}` } });
  await request.post('/api/test/engine?paused=false&seconds=120');
  await request.put('/api/queue/paused', { data: { paused: false } });
}

test('gallery', async ({ page }) => {
  await gallery(page);
  await shot(page, 'gallery');
});

test('image', async ({ page }) => {
  await gallery(page);
  await cards(page).nth(7).click();
  await expect(page.getByRole('complementary', { name: 'Details' }).locator('img[data-main]')).toBeVisible();
  await shot(page, 'image');
});

test('new-task', async ({ page }) => {
  await gallery(page);
  await cards(page).nth(5).click();
  await page.keyboard.press('Space');
  await expect(page.getByRole('dialog').getByRole('button', { name: /^Queue \d/ })).toBeVisible();
  await shot(page, 'new-task');
});

test('queue', async ({ page, request }) => {
  await jobs(request);
  await page.goto('/#tab=queue');
  await expect(page.locator('tr[data-job]').nth(5)).toBeVisible();
  await page.getByRole('button', { name: 'Minimise preview' }).click();
  await shot(page, 'queue');
});

test('canvas', async ({ page }) => {
  await gallery(page);
  await cards(page).nth(1).click({ button: 'right' });
  await page.getByRole('menuitem', { name: 'Open in canvas' }).click();
  await expect(page.locator('.react-flow__node').nth(4)).toBeVisible();
  await page.waitForTimeout(800);
  await shot(page, 'canvas');
});

test('start', async ({ page }) => {
  await page.goto('/#tab=start');
  await page.getByPlaceholder('Describe the image').fill('still alpine lake at sunset, mountains reflected in the water, warm sky');
  await shot(page, 'start');
});

test('enhance', async ({ page }) => {
  await gallery(page);
  await cards(page).nth(5).click({ button: 'right' });
  await page.getByRole('menuitem', { name: /^Enhance/ }).first().hover();
  await page.waitForTimeout(400);
  await page.screenshot({ path: `${DIR}/enhance.png` });
});

test('compare', async ({ page }) => {
  await gallery(page);
  await cards(page).nth(1).click({ modifiers: ['Control'] });
  await cards(page).nth(9).click({ modifiers: ['Control'] });
  await page.getByRole('toolbar', { name: 'Selection' }).getByRole('button', { name: 'Compare' }).click();
  await expect(page.getByRole('dialog')).toBeVisible();
  await shot(page, 'compare');
});

test('matrix', async ({ page }) => {
  await gallery(page);
  await page.getByText('Matrix', { exact: true }).click();
  await page.waitForTimeout(800);
  await shot(page, 'matrix');
});

test('scenes', async ({ page }) => {
  await gallery(page);
  const its = (await (await page.request.get('/api/images?kind=images&limit=100')).json()).items as { id: number; thumb: string; file: string }[];
  const [a, b, c] = [its[2], its[9], its[14]], video = (x: typeof a) => ({ id: x.id, thumb: x.thumb, file: x.file });
  const scene = (id: number, prompt: string, state: string, x?: typeof a) => ({ id, prompt, seconds: 5 + id, seed: id, state, error: null, job: `job-${id}`, video: x ? video(x) : null });
  await page.route(/\/api\/films\/1$/, r => r.fulfill({ json: { id: 1, title: 'The lake at dusk', path: 'local:shelf/Video/h3_reference_to_video_turbo.json', pictures: [a, b, c].map(x => ({ id: x.id, thumb: x.thumb })),
    common: 'Late autumn, low warm light, 35mm film.', music: false, keep: false, settings: {}, error: null, joining: false, video: null, scenes: [
      scene(1, 'Wide shot of the valley in picture 1. Mist moves over the water. Audio: wind, a bird far away.', 'done', a),
      scene(2, 'The camera glides low over the lake in picture 2 toward the shore. Audio: small waves.', 'done', b),
      scene(3, 'The hill in picture 3 against the last light. The camera rises slowly. Audio: the wind stops.', 'running')] } }));
  await page.route(/\/api\/films$/, r => r.fulfill({ json: [{ id: 1, title: 'The lake at dusk', scenes: 3, done: 2, failed: 0, changed_at: 1, thumb: a.thumb, video: null }] }));
  await page.route(/\/api\/apply\/\d+\/settings/, async r => { const got = await r.fetch(), body = await got.json(); await r.fulfill({ response: got, json: { ...body, missing: [] } }); });
  await page.goto('/#tab=library&tool=films');
  await page.getByRole('button', { name: 'Open The lake at dusk' }).click();
  await expect(page.locator('[data-scene="1"] img')).toBeVisible();
  await shot(page, 'scenes');
});

test('editor', async ({ page }) => {
  await page.goto('/#tab=editor');
  await page.getByRole('button', { name: 'New project' }).click();
  const picker = page.getByRole('dialog', { name: 'Add media' });
  for (const i of [0, 1, 2]) await picker.locator('[aria-pressed]').nth(i).click();
  await picker.getByRole('button', { name: 'Add', exact: true }).click();
  await expect(page.locator('img.reel-frame')).toBeVisible({ timeout: 30_000 });
  await shot(page, 'editor');
});

test.describe('on a phone', () => {
  const { defaultBrowserType: _, ...phone } = devices['iPhone 13'];
  test.use({ ...phone, deviceScaleFactor: 2 });
  test('phone', async ({ page }) => {
    await gallery(page);
    await shot(page, 'phone');
  });
});
