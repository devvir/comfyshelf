// The video editor (editor/, its own service; opened from a video or the icon among the bar's tools) in a real browser, against the real editor rendering
// real frames (tests/e2e_server.py starts it when melt and ffmpeg are installed; without them these tests skip).
import { expect, test, type APIRequestContext, type Page } from './fixtures';

const editorUp = async (request: APIRequestContext) => (await request.get('/api/editor/v1/capabilities')).ok();
const videoCount = async (request: APIRequestContext) => (await (await request.get('/api/images?kind=videos&limit=100')).json()).items.length;

/** Two videos of five seconds (8 frames a second), arrived in the gallery as the engine's do. */
async function twoVideos(request: APIRequestContext) {
  const before = await videoCount(request);
  await request.post('/api/test/drop-video?name=cs-91~aaaaaaaa_00001_.mp4&steps=1&seed=91');
  await request.post('/api/test/drop-video?name=cs-92~bbbbbbbb_00001_.mp4&steps=1&seed=92');
  await expect.poll(() => videoCount(request), { timeout: 20_000 }).toBe(before + 2);
  return before + 2;
}

const clips = (page: Page) => page.locator('.reel-clip');

test.beforeEach(async ({ page, request }) => {
  test.skip(!(await editorUp(request)), 'the editor renders with melt and ffmpeg, which this machine does not have');
  page.on('pageerror', e => { throw e; });
});

test.afterEach(async ({ request }) => { await request.post('/api/test/unmake'); });

test('the video editor: a project from two videos, cut, sped up, coloured, undone, and exported to the gallery', async ({ page, request }) => {
  const videos = await twoVideos(request);
  await page.goto('/#tab=gallery');
  await expect(page.getByRole('tab', { name: /editor/i })).toHaveCount(0);  // not a tab: an icon beside Settings
  await page.getByRole('button', { name: 'Video editor' }).click();
  await expect(page).toHaveURL(/#tab=editor/);
  await page.getByRole('button', { name: 'New project' }).click();
  const picker = page.getByRole('dialog', { name: 'Add media' });
  await expect(picker.getByText('Choose one or more')).toBeVisible();
  const items = picker.locator('[aria-pressed]');
  await expect(items).toHaveCount(2);
  await items.nth(0).click();
  await items.nth(1).click();
  await expect(picker.getByText('2 chosen, placed in this order')).toBeVisible();
  await picker.getByRole('button', { name: 'Add', exact: true }).click();
  await expect(page).toHaveURL(/#tab=editor&edit=project_/);  // the project is in the address: Back and links reach it
  await expect(clips(page)).toHaveCount(2);
  expect((await page.locator('.reel').boundingBox())!.width).toBeGreaterThan(page.viewportSize()!.width - 20);  // it has the whole page
  await expect(page.locator('img.reel-frame')).toBeVisible({ timeout: 20_000 });  // the frame under the playhead, rendered (the renderer starts cold)

  // the playhead in the middle of the first clip (60 pixels a second: 2.5 s in), then a split there
  const ruler = page.locator('.reel-ruler');
  const box = (await ruler.boundingBox())!;
  await ruler.click({ position: { x: 132 + 150, y: box.height / 2 } });
  await expect(page.locator('.reel-time')).toContainText('0:02.04');
  await page.getByRole('button', { name: 'Split at the playhead (S)' }).click();
  await expect(clips(page)).toHaveCount(3);
  await page.getByRole('button', { name: 'Undo Split' }).click();
  await expect(clips(page)).toHaveCount(2);
  await page.keyboard.press('s');  // the key does what the button does
  await expect(clips(page)).toHaveCount(3);

  // the first part twice as fast: it lasts half as long, and what follows moves up
  const first = clips(page).first();
  const wide = (await first.boundingBox())!.width;
  await first.click();
  const settings = page.getByRole('complementary', { name: 'Settings' });
  await settings.getByRole('button', { name: '2× speed' }).click();
  await expect.poll(async () => Math.round((await first.boundingBox())!.width)).toBe(Math.round(wide / 2));
  await expect(first).toContainText('2×');

  // a colour effect, its settings drawn from the editor's own description of it
  await settings.getByLabel('Add effect').selectOption('color');
  await expect(settings.locator('legend', { hasText: 'Colour' })).toBeVisible();
  await expect(settings.getByText('Saturation')).toBeVisible();
  await expect(first).toContainText('fx 1');

  // a text effect: lines of text, a colour, and settings shown only with their switch on
  await settings.getByLabel('Add effect').selectOption('text');
  await expect(first).toContainText('fx 2');
  const text = settings.getByRole('textbox', { name: 'Text' });
  await text.fill('Day one\nThe coast');
  await text.blur();
  await settings.getByLabel('Colour', { exact: true }).fill('#ffaa00');
  await expect(settings.getByText('Background colour')).toHaveCount(0);
  await settings.getByText('Background', { exact: true }).click();
  await expect(settings.getByText('Background colour')).toBeVisible();
  await expect(text).toHaveValue('Day one\nThe coast');  // kept by the editor, not only typed
  await expect(settings.getByLabel('Colour', { exact: true })).toHaveValue('#ffaa00');

  // the frame under the playhead held for two seconds: a clip of its own, then undone
  const count = await clips(page).count();
  await page.getByRole('button', { name: 'Hold the frame under the playhead for two seconds (F)' }).click();
  await expect(clips(page).filter({ hasText: 'held' })).toHaveCount(1);
  await page.keyboard.press('Control+z');
  await expect(clips(page).filter({ hasText: 'held' })).toHaveCount(0);
  await expect(clips(page)).toHaveCount(count);

  // a refused edit says why and changes nothing: a transition needs two clips that touch, selected
  await expect(page.getByRole('button', { name: 'Transition between the two clips (T)' })).toBeDisabled();

  // the frame under the playhead, kept as a picture in the gallery
  const pictures = async () => (await (await request.get('/api/images?kind=images&limit=200')).json()).items.length;
  const before = await pictures();
  await page.getByRole('button', { name: 'Save this frame as a picture' }).click();
  await expect(page.getByText('The frame was saved. It is in the gallery.')).toBeVisible();
  await expect.poll(pictures, { timeout: 20_000 }).toBe(before + 1);

  // exported: the video goes to the gallery
  await page.getByRole('button', { name: 'Render the video to the library' }).click();
  await expect(page.getByText('The video was exported. It is in the gallery.')).toBeVisible({ timeout: 60_000 });
  await expect.poll(() => videoCount(request), { timeout: 20_000 }).toBe(videos + 1);

  // Back: the list of projects, this one in it
  await page.goBack();
  await expect(page).toHaveURL(/#tab=editor$/);
  await expect(page.getByRole('button', { name: /2 videos|Untitled/ }).first()).toBeVisible();
});

test("a video's menu opens it, or the videos selected with it, in the editor", async ({ page, request }) => {
  await twoVideos(request);
  await page.goto('/#tab=gallery');
  await page.getByRole('radio', { name: 'Videos' }).or(page.getByText('Videos', { exact: true })).first().click();
  const video = page.locator('[data-i]').filter({ has: page.locator('[aria-label="Video"]') });
  await expect(video).toHaveCount(2);
  for (const i of [0, 1]) {
    await video.nth(i).hover();
    await video.nth(i).locator('[data-select]').click();
  }
  await video.nth(0).click({ button: 'right' });
  await page.getByRole('menu').getByText('Edit these 2...').click();
  await expect(page).toHaveURL(/#tab=editor&edit=project_/);
  await expect(clips(page)).toHaveCount(2);
});

test('a link to a project that is gone says so, and leads back to the projects', async ({ page }) => {
  await page.goto('/#tab=editor&edit=project_gone');
  await expect(page.getByText('This project is not there any more.')).toBeVisible();
  await page.locator('.reel-loading').getByRole('button', { name: 'All projects' }).click();
  await expect(page).toHaveURL(/#tab=editor$/);
  await expect(page.getByRole('heading', { name: 'Video projects' })).toBeVisible();
});

test('Ctrl+Tab goes round the tabs of the bar, never into the video editor (a view opened from its icon)', async ({ page }) => {
  // Ctrl+Tab is the page's only in the installed app (a browser keeps it for its own tabs): that, as the page sees it
  await page.addInitScript(() => {
    const real = window.matchMedia.bind(window);
    window.matchMedia = (q: string) => q.includes('display-mode: standalone') ? { ...real(q), matches: true, media: q } as MediaQueryList : real(q);
  });
  await page.goto('/#tab=gallery');
  await expect(page.locator('[data-gallery]')).toBeVisible();
  const bar = await page.getByRole('tablist').first().getByRole('tab').count();
  const seen: string[] = [];
  for (let i = 0; i < bar + 1; i++) {
    await page.keyboard.press('Control+Tab');
    const was = seen[seen.length - 1] ?? 'tab=gallery';
    await expect.poll(async () => new URLSearchParams((await page.evaluate(() => location.hash)).slice(1)).get('tab')).not.toBe(new URLSearchParams(was).get('tab'));
    seen.push((await page.evaluate(() => location.hash)).slice(1));
  }
  expect(seen.some(h => h.includes('tab=editor'))).toBe(false);
  expect(new URLSearchParams(seen[bar - 1]).get('tab')).toBe('gallery');  // round once: back where it started
});
