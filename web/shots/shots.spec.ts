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

test('movies', async ({ page }) => {
  await gallery(page);
  const its = (await (await page.request.get('/api/images?kind=images&limit=100')).json()).items as { id: number; thumb: string; file: string }[];
  const [a, b, c] = [its[2], its[9], its[14]], of = (name: string, what: string, x?: typeof a, more = {}) => ({ name, what, picture: x?.id ?? null, look: '', voice: '', also: [], ...more });
  const said = (text: string, more = {}) => ({ text, seconds: null, fixed: false, ...more });
  const m = await (await page.request.post('/api/x/movies/movies', { data: { title: 'The lake at dusk', path: 'local:shelf/Video/h3_reference_to_video_turbo.json' } })).json();
  const saved = await (await page.request.put(`/api/x/movies/movies/${m.id}`, { data: { ...m, look: 'Late autumn, low warm light.', brief: { ...m.brief, kind: 'drama', style: 'film35', seconds: 30, tone: 'Quiet, with something left unsaid.' },
    story: 'Clara walks down the valley to the lake while the mist lifts. She waits on the shore for a few seconds. "He said dusk," she says. Then somebody waves from the hill.',
    cast: [of('the valley', 'place', a), of('the lake', 'place', b), of('the hill', 'place', c), of('Clara', 'woman', undefined, { look: 'a woman in a long green coat', voice: 'low, tired' })],
    scenes: [{ place: 'The valley, late afternoon', about: 'Clara walks to the lake.', shots: [said('Mist moves over the grass. Clara walks down the path, small in the frame.', { size: 'wide', sound: 'wind, a bird far away' }), said('Clara stops and looks ahead.', { size: 'medium', angle: 'behind' })] },
      { place: 'The lake, at dusk', about: 'She waits. Nobody comes.', shots: [said('Clara stands on the shore for a few seconds.', { size: 'wide' }), said('Clara says: "He said dusk."', { size: 'close', move: 'push_in' })] },
      { place: 'The hill, last light', about: 'Somebody waves.', shots: [said('Somebody on top of the hill waves slowly.', { size: 'extreme_wide', move: 'rise' })] }] } })).json();
  const how = [{ state: 'done', video: a }, { state: 'done', video: b }, { state: 'running' }];
  const shown = { ...saved, to_make: 0, scenes: saved.scenes.map((x: object, i: number) => ({ ...x, job: `job-${i}`, state: how[i].state, video: how[i].video ? { id: how[i].video!.id, thumb: how[i].video!.thumb, file: how[i].video!.file } : null })) };
  await page.route(new RegExp(`/api/x/movies/movies/${m.id}$`), r => r.fulfill({ json: shown }));
  await page.route(/\/api\/x\/movies\/writers$/, r => r.fulfill({ json: [{ file: 'a', label: "MiniMax H3's (32B)", url: '', folder: '', here: true }] }));
  await page.route(/\/api\/(apply\/\d+\/settings|needs$)/, async r => { const got = await r.fetch(), body = await got.json(); await r.fulfill({ response: got, json: { ...body, missing: [], unknown: null } }); });
  await page.goto(`/#tab=movies%2F${m.id}`);
  await page.reload();
  await expect(page.locator('[data-scene="1"] img').first()).toBeVisible();
  await shot(page, 'movies');
});

test('editor', async ({ page }) => {
  await page.goto('/#tab=editor');
  await page.getByRole('button', { name: 'New project' }).click();
  const picker = page.getByRole('dialog', { name: 'Add media' });
  for (const i of [0, 1, 2]) await picker.locator('[aria-pressed]').nth(i).click();
  await picker.getByRole('button', { name: 'Add', exact: true }).click();
  await expect(page.locator('img.reel-frame')).toBeVisible({ timeout: 30_000 });
  await page.getByRole('button', { name: 'Add at the playhead' }).click();
  await page.getByRole('menuitem', { name: 'Title' }).click();
  const words = page.getByRole('textbox', { name: 'Text' });
  await words.fill('The lake at dusk');
  await words.blur();
  await page.waitForTimeout(1500);
  await expect(page.locator('.reel-screen .reel-spinner')).toHaveCount(0, { timeout: 20_000 });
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
