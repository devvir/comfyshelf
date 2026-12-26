// Scenes: a film written scene by scene, from the pictures of its characters (features/films, app/films.py).
import { expect, test } from './fixtures';

const cards = (page: import('@playwright/test').Page) => page.locator('[data-gallery] [data-i]');

test('a film: written from the pictures picked, queued a job a scene, and its script opened again from Library', async ({ page, request }) => {
  test.setTimeout(90_000);
  await request.put('/api/queue/paused', { data: { paused: true } });
  // an engine with the model (the tests' has none): nothing is missing
  await page.route(/\/api\/apply\/\d+\/settings/, async r => { const a = await r.fetch(), body = await a.json(); await r.fulfill({ response: a, json: { ...body, missing: [] } }); });
  try {
    await page.goto('/#tab=gallery');
    for (const k of [0, 1]) { await cards(page).nth(k).hover(); await cards(page).nth(k).locator('[data-select]').click(); }
    await cards(page).nth(0).click({ button: 'right' });
    await page.getByRole('menuitem', { name: 'Convert 2 to video' }).hover();
    await page.getByRole('menuitem', { name: 'Scenes (MiniMax H3)...' }).click();
    const win = page.getByRole('dialog', { name: 'Scenes' });
    await expect(win.getByText('Picture 2')).toBeVisible();
    // a third picture from the gallery, and taken out again
    await win.getByRole('button', { name: 'Add pictures...' }).click();
    const picker = page.getByRole('dialog', { name: 'Add pictures' });
    await picker.locator('button[aria-pressed]').nth(4).click();
    await picker.getByRole('button', { name: 'Add', exact: true }).click();
    await expect(win.getByText('Picture 3')).toBeVisible();
    await win.getByRole('button', { name: 'Remove picture 3' }).click();
    await expect(win.getByText('Picture 3')).toHaveCount(0);
    await win.getByLabel('Title', { exact: true }).fill('At the cafe');
    await win.getByLabel('Every scene').fill('A small cafe at dusk.');
    const queue = win.getByRole('button', { name: /^Queue \d/ });
    await expect(queue).toBeDisabled();
    await win.getByLabel('Scene 1', { exact: true }).fill('Wide shot. The man in picture 1 comes in.');
    await expect(win.getByText('Scene 2 is empty')).toBeVisible();
    await win.getByLabel('Scene 2', { exact: true }).fill('Close-up of the woman in picture 2.');
    await win.getByRole('button', { name: 'Add scene' }).click();
    await win.getByLabel('Scene 3', { exact: true }).fill('They laugh.');
    // moved up with its handle, its words go with it
    await win.getByRole('button', { name: 'Move scene 3', exact: true }).focus();
    await page.keyboard.press('ArrowUp');
    await expect(win.getByLabel('Scene 2', { exact: true })).toHaveValue('They laugh.');
    await win.getByRole('button', { name: 'Remove scene 2' }).click();
    await win.getByLabel('Length of scene 2').fill('7');
    await expect(queue).toHaveText(/Queue 2/);
    const sent = page.waitForRequest(r => r.url().endsWith('/api/films') && r.method() === 'POST');
    await queue.click();
    const body = (await sent).postDataJSON();
    expect(body.scenes.map((x: { prompt: string; seconds: number }) => [x.prompt, x.seconds])).toEqual([['Wide shot. The man in picture 1 comes in.', 5], ['Close-up of the woman in picture 2.', 7]]);
    await expect(win).toHaveCount(0);  // it closes: what was asked is stored
    // Library > Films lists it; each scene says how it is doing (the tests' engine lacks the model: they could not be queued)
    await page.goto('/#tab=library&tool=films');
    const film = page.locator('[data-film]').first();
    await expect(film).toContainText('At the cafe');
    await expect(film).toContainText('2 to make again', { timeout: 15_000 });
    await film.getByRole('button', { name: 'Open At the cafe' }).click();
    await expect(win.getByLabel('Scene 1', { exact: true })).toHaveValue('Wide shot. The man in picture 1 comes in.');
    await expect(win.locator('[data-scene]').first()).toContainText('Failed');
    await win.getByRole('button', { name: 'Close', exact: true }).last().click();
    await film.getByRole('button', { name: 'Delete At the cafe' }).click();
    await page.getByRole('dialog').getByRole('button', { name: 'Delete' }).click();
    await expect(page.getByText('At the cafe')).toHaveCount(0);
  } finally {
    await page.unrouteAll({ behavior: 'ignoreErrors' });
    await request.post('/api/queue/clear');
    await request.put('/api/queue/paused', { data: { paused: false } });
  }
});

test("a film's window: one scene changed is one to make, and what holds for all is all of them; a done scene shows its video", async ({ page, request }) => {
  const it = (await (await request.get('/api/images', { params: { limit: 2, kind: 'images', meta: 'with' } })).json()).items as { id: number; thumb: string; file: string }[];
  const video = { id: it[0].id, thumb: it[0].thumb, file: it[0].file };
  const scene = (id: number, x: object) => ({ id, prompt: `Scene number ${id}.`, seconds: 5, seed: id, state: 'done', error: null, job: `job-${id}`, video, ...x });
  const film = { id: 7, title: 'A test', path: 'local:shelf/Video/h3_reference_to_video.json', pictures: it.map(x => ({ id: x.id, thumb: x.thumb })), common: 'Dusk.', music: false, keep: false, settings: {}, error: null, joining: false, video,
    scenes: [scene(1, {}), scene(2, { state: 'running', video: null }), scene(3, {})] };
  await page.route(/\/api\/apply\/\d+\/settings/, async r => { const a = await r.fetch(), body = await a.json(); await r.fulfill({ response: a, json: { ...body, missing: [] } }); });
  await page.route(/\/api\/films\/7$/, r => r.fulfill({ json: film }));
  await page.route(/\/api\/films$/, r => r.fulfill({ json: [{ id: 7, title: 'A test', scenes: 3, done: 2, failed: 0, changed_at: 1, thumb: it[0].thumb, video: null }] }));
  for (const phone of [false, true]) {
    if (phone) await page.setViewportSize({ width: 390, height: 800 });
    await page.goto('/#tab=library&tool=films');
    await page.reload();
    await page.getByRole('button', { name: 'Open A test' }).click();
    const win = page.getByRole('dialog', { name: 'Scenes' });
    await expect(win.locator('[data-scene="1"] img')).toBeVisible();
    await expect(win.locator('[data-scene="2"]')).toContainText('Being made');
    await expect(win.getByRole('button', { name: 'Save', exact: true })).toBeDisabled();  // as it was: nothing to do
    if (phone) { const b = (await win.locator('[data-scene="1"]').boundingBox())!; expect(b.x + b.width).toBeLessThanOrEqual(390); }
    await win.getByLabel('Scene 1', { exact: true }).fill('Another opening.');
    await expect(win.getByRole('button', { name: 'Queue 1', exact: true })).toBeEnabled();
    await expect(win.locator('[data-scene="1"]')).toContainText('To be made again');
    await win.locator('[data-scene="3"]').getByRole('button', { name: 'Make again' }).click();
    await expect(win.getByRole('button', { name: 'Queue 2', exact: true })).toBeVisible();
    await win.getByLabel('Every scene').fill('Dawn.');
    await expect(win.getByRole('button', { name: 'Queue 3', exact: true })).toBeVisible();
    await expect(win.locator('[data-scene="2"]')).toContainText('To be made again');
    await expect(win.getByRole('button', { name: 'Queue 3', exact: true })).toBeInViewport();  // always in reach, however many scenes
    await page.screenshot({ path: `/tmp/film-${phone ? 'phone' : 'desk'}.png` });
    await win.getByRole('button', { name: 'Close', exact: true }).last().click();
    await page.getByRole('button', { name: 'Discard' }).click();
    await expect(win).toHaveCount(0);
  }
  await page.unrouteAll({ behavior: 'ignoreErrors' });
});
