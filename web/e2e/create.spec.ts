// The New task button in the top bar (features/create): from words or a file, to an image or a video, then what to do
// with the file, then the usual New task, opened for that kind.
import { expect, test, type Page } from './fixtures';

const start = async (page: Page) => {
  await page.goto('/');
  await page.getByRole('banner').getByRole('button', { name: 'New task' }).click();
  return page.getByRole('dialog', { name: 'New task' });
};
/** A small photograph: no workflow in it. */
const photo = async (page: Page) => Buffer.from(await page.evaluate(() => {
  const c = document.createElement('canvas'); c.width = 640; c.height = 480;
  const g = c.getContext('2d')!; g.fillStyle = `rgb(${Math.random() * 255},90,60)`; g.fillRect(0, 0, 640, 480);
  return c.toDataURL('image/jpeg').split(',')[1];
}), 'base64');
const option = (win: ReturnType<Page['locator']>, name: string) => win.locator('label').filter({ hasText: new RegExp(`^${name}$`) });

test('from text: straight to New task, for an image or for a video', async ({ page }) => {
  const win = await start(page);
  await win.getByRole('button', { name: 'Continue' }).click();
  await expect(win.getByText('a new image')).toBeVisible();
  await page.keyboard.press('Escape');
  const asked = page.waitForRequest(r => r.url().includes('/api/gen/template') && r.url().includes('kind%3At2v'));
  const again = await start(page);
  await option(again, 'Video').click();
  await again.getByRole('button', { name: 'Continue' }).click();
  await asked;
  await expect(again.getByText('a new video')).toBeVisible();
});

test('from a file: uploaded, then what to do with it; the same choices as its menu', async ({ page, request }) => {
  const total = async () => (await (await request.get('/api/images?meta=all&limit=1')).json()).total as number;
  const before = await total();
  const win = await start(page);
  await expect(win.getByRole('button', { name: 'Upload...' })).toBeHidden();
  await option(win, 'Image or video').click();
  await expect(win.getByRole('button', { name: 'Continue' })).toBeDisabled();
  await win.getByLabel('Image or video', { exact: true }).last().setInputFiles({ name: 'beach.jpg', mimeType: 'image/jpeg', buffer: await photo(page) });
  await expect(win.getByRole('img', { name: 'Your image' })).toBeVisible({ timeout: 20_000 });
  expect(await total()).toBe(before);  // brought for this task: not the gallery's
  await win.getByRole('button', { name: 'Continue' }).click();
  await expect(win.getByRole('button', { name: 'Restore photograph...' })).toBeVisible();
  await win.getByRole('button', { name: 'Back', exact: true }).click();
  await expect(win.getByRole('img', { name: 'Your image' })).toBeVisible();  // as it was left
  await win.getByRole('button', { name: 'Continue' }).click();
  await win.getByRole('button', { name: 'Change the image with a prompt...' }).click();
  await expect(win.getByText(/^From image #/)).toBeVisible();
  await expect(page.getByText(/No image or video with a ComfyUI workflow/)).toHaveCount(0);
  await page.keyboard.press('Escape');
  const id = (await (await request.get('/api/images', { params: { limit: 1, meta: '' } })).json()).items[0].id;
  // to a video there is one thing to do: no second step
  const video = await start(page);
  await option(video, 'Image or video').click();
  await option(video, 'Video').click();
  await video.getByLabel('Image or video', { exact: true }).last().setInputFiles({ name: 'beach2.jpg', mimeType: 'image/jpeg', buffer: await photo(page) });
  await expect(video.getByRole('img', { name: 'Your image' })).toBeVisible({ timeout: 20_000 });
  const asked = page.waitForRequest(r => r.url().includes('/api/gen/template') && r.url().includes('kind%3Ai2v'));
  await video.getByRole('button', { name: 'Continue' }).click();
  await asked;
  expect(id).toBeGreaterThan(0);
  expect(await total()).toBe(before);  // neither image went to the gallery
});

test('an image brought for a task goes to the gallery when asked, or when the image itself is worked on', async ({ page, request }) => {
  const total = async () => (await (await request.get('/api/images?meta=all&limit=1')).json()).total as number;
  const before = await total();
  const win = await start(page);
  await option(win, 'Image or video').click();
  await win.getByLabel('Image or video', { exact: true }).last().setInputFiles({ name: 'old.jpg', mimeType: 'image/jpeg', buffer: await photo(page) });
  await expect(win.getByRole('img', { name: 'Your image' })).toBeVisible({ timeout: 20_000 });
  expect(await total()).toBe(before);
  await win.getByRole('checkbox', { name: 'Also keep an uploaded image in the gallery' }).check();
  await expect.poll(total, { timeout: 20_000 }).toBe(before + 1);
  await expect(win.getByRole('img', { name: 'Your image' })).toBeVisible();
});

test('what an extension adds is under To: a 3D model of an image, not of words', async ({ page, request }) => {
  const total = async () => (await (await request.get('/api/images?meta=all&limit=1')).json()).total as number;
  const before = await total();
  const win = await start(page);
  await expect(win.getByRole('radio', { name: '3D model', exact: true })).toBeDisabled();  // from words: no template makes one
  await option(win, 'Image or video').click();
  await option(win, '3D model').click();
  await win.getByLabel('Image or video', { exact: true }).last().setInputFiles({ name: 'chair.jpg', mimeType: 'image/jpeg', buffer: await photo(page) });
  await expect(win.getByRole('img', { name: 'Your image' })).toBeVisible({ timeout: 20_000 });
  const asked = page.waitForRequest(r => r.url().includes('/api/gen/template') && r.url().includes('kind%3Ai2m'));
  await win.getByRole('button', { name: 'Continue' }).click();
  await asked;
  expect(await total()).toBe(before);  // the image is for the model: it is kept with it, not in the gallery
});

test('a video uploaded can only become a video, and offers what works on videos', async ({ page }) => {
  const win = await start(page);
  await option(win, 'Image or video').click();
  await win.getByLabel('Image or video', { exact: true }).last().setInputFiles('e2e/files/clip.webm');
  await expect(win.getByRole('img', { name: 'Your video' })).toBeVisible({ timeout: 20_000 });
  await expect(win.getByRole('radio', { name: 'Video', exact: true })).toBeChecked();
  await expect(win.getByRole('radio', { name: 'Image', exact: true })).toBeDisabled();
  await win.getByRole('button', { name: 'Continue' }).click();
  await win.getByRole('button', { name: 'Skip' }).click();  // (trimming it first: a step of its own, below)
  await expect(win.getByRole('button', { name: 'Smoother motion...' })).toBeVisible();
});

test('an image of the gallery is chosen in place of an upload, and stays where it is', async ({ page, request }) => {
  const total = async () => (await (await request.get('/api/images?meta=all&limit=1')).json()).total as number;
  const before = await total();
  const win = await start(page);
  await option(win, 'Image or video').click();
  await win.getByRole('button', { name: 'Choose from the gallery...' }).click();
  const picker = page.getByRole('dialog', { name: 'Choose an image or a video' });
  await picker.locator('button[aria-pressed]').first().click();
  await expect(win.getByRole('img', { name: /Your (image|video)/ })).toBeVisible({ timeout: 20_000 });
  await expect(win.getByRole('button', { name: 'Continue' })).toBeEnabled();
  expect(await total()).toBe(before);
});

test('a video can be trimmed on the way: a step of its own, done or skipped', async ({ page }) => {
  const clip = await import('fs').then(fs => fs.readFileSync(new URL('./files/clip.webm', import.meta.url)));  // 16 frames at 8 a second
  await page.route('**/clip.webm*', r => {
    const m = /bytes=(\d+)-(\d*)/.exec(r.request().headers()['range'] ?? ''), from = m ? +m[1] : 0, to = m?.[2] ? +m[2] : clip.length - 1;
    return r.fulfill({ status: m ? 206 : 200, body: clip.subarray(from, to + 1), contentType: 'video/webm',
      headers: { 'Accept-Ranges': 'bytes', ...(m ? { 'Content-Range': `bytes ${from}-${to}/${clip.length}` } : {}) } });
  });
  // the file chosen is a video, as its details say (the test library has pictures)
  await page.route(/\/api\/images\/\d+(\?|$)/, async r => {
    const res = await r.fetch().catch(() => null);
    if (!res) return;
    const body = await res.json();
    const frames = [0, 1, 2, 3, 4, 5, 6, 7].map(i => `data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="16" height="9"><rect width="16" height="9" fill="hsl(${i * 40} 50% 45%)"/></svg>`)}`);
    await r.fulfill({ response: res, json: { ...body, path: 'videos/default/clip.webm', file: '/clip.webm', fps: 8, frame_count: 16, frames } });
  });
  let cut: { start: number; end: number; keep_original: boolean } | null = null, asked = 0;
  await page.route(/\/api\/x\/trim\/videos\/(\d+)$/, r => { cut = r.request().postDataJSON(); asked = +r.request().url().split('/').pop()!; return r.fulfill({ json: { id: asked } }); });
  const win = await start(page);
  await option(win, 'Image or video').click();
  await win.getByRole('button', { name: 'Choose from the gallery...' }).click();
  await page.getByRole('dialog', { name: 'Choose an image or a video' }).locator('button[aria-pressed]').first().click();
  await expect(win.getByRole('img', { name: 'Your video' })).toBeVisible({ timeout: 20_000 });
  await win.getByRole('button', { name: 'Continue' }).click();
  // the step: the video, its frames, and the window's own Back and Skip beside the step's button
  await expect(win.getByRole('heading', { name: 'Trim the video' })).toBeVisible();
  const go = win.getByRole('button', { name: 'Trim and continue' });
  await expect(go).toBeDisabled();  // nothing cut yet: Skip goes on with the whole video
  await win.getByRole('button', { name: 'Back', exact: true }).click();
  await expect(win.getByRole('button', { name: 'Continue' })).toBeVisible();
  await win.getByRole('button', { name: 'Continue' }).click();
  const end = win.getByRole('slider', { name: 'Keep end' });
  await end.focus();
  for (let i = 0; i < 4; i++) await page.keyboard.press('ArrowLeft');
  await expect(go).toBeEnabled();
  await go.click();
  await expect(win.getByRole('heading', { name: 'Trim the video' })).toHaveCount(0);
  expect(asked).toBeGreaterThan(0);
  expect(cut!.start).toBeCloseTo(0.5 / 8, 3);
  expect(cut!.end).toBeCloseTo(11.5 / 8, 3);
  expect(cut!.keep_original).toBe(false);
  // skipped: the same place, with nothing asked of the server
  cut = null;
  const again = await start(page);
  await option(again, 'Image or video').click();
  await again.getByRole('button', { name: 'Choose from the gallery...' }).click();
  await page.getByRole('dialog', { name: 'Choose an image or a video' }).locator('button[aria-pressed]').first().click();
  await expect(again.getByRole('img', { name: 'Your video' })).toBeVisible({ timeout: 20_000 });
  await again.getByRole('button', { name: 'Continue' }).click();
  await again.getByRole('button', { name: 'Skip' }).click();
  await expect(again.getByRole('heading', { name: 'Trim the video' })).toHaveCount(0);
  expect(cut).toBeNull();
});
