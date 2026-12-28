// The video editor (editor/, its own service; opened from a video or the icon among the bar's tools) in a real browser, against the real editor rendering
// real frames (tests/e2e_server.py starts it when melt and ffmpeg are installed; without them these tests skip).
import { expect, test, type APIRequestContext, type Page } from './fixtures';

const editorUp = async (request: APIRequestContext) => (await request.get('/api/x/editor/v1/capabilities')).ok();
const videoCount = async (request: APIRequestContext) => (await (await request.get('/api/images?kind=videos&limit=100')).json()).items.length;

/** Two videos of five seconds (8 frames a second), arrived in the gallery as the engine's do. */
async function twoVideos(request: APIRequestContext) {
  const before = await videoCount(request);
  await request.post('/api/test/drop-video?name=cs-91~aaaaaaaa_00001_.mp4&steps=1&seed=91');
  await request.post('/api/test/drop-video?name=cs-92~bbbbbbbb_00001_.mp4&steps=1&seed=92');
  await expect.poll(() => videoCount(request), { timeout: 20_000 }).toBe(before + 2);
  return before + 2;
}

/** A sound of so many seconds: a low tone. */
function wav(seconds: number): Buffer {
  const rate = 8000, n = rate * seconds, b = Buffer.alloc(44 + n);
  b.write('RIFF', 0); b.writeUInt32LE(36 + n, 4); b.write('WAVEfmt ', 8); b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22);
  b.writeUInt32LE(rate, 24); b.writeUInt32LE(rate, 28); b.writeUInt16LE(1, 32); b.writeUInt16LE(8, 34); b.write('data', 36); b.writeUInt32LE(n, 40);
  for (let i = 0; i < n; i++) b[44 + i] = 128 + Math.round(60 * Math.sin(i * 2 * Math.PI * 220 / rate));
  return b;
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
  await expect(page.getByRole('tab', { name: /editor/i })).toHaveCount(0);  // no tab until it is used: an icon beside the menu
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
  await expect(page).toHaveURL(/#tab=editor\/project_/);  // the project is in the address: Back and links reach it
  await expect(clips(page)).toHaveCount(2);
  expect((await page.locator('.reel').boundingBox())!.width).toBeGreaterThan(page.viewportSize()!.width - 20);  // it has the whole page
  await expect(page.locator('img.reel-frame')).toBeVisible({ timeout: 20_000 });  // the frame under the playhead, rendered (the renderer starts cold)

  // the playhead in the middle of the first clip (60 pixels a second: 2.5 s in), then a split there
  const ruler = page.locator('.reel-ruler');
  const box = (await ruler.boundingBox())!;
  await ruler.click({ position: { x: 132 + 150, y: box.height / 2 } });
  await expect(page.getByRole('textbox', { name: 'Go to a time' })).toHaveValue('0:02.04');
  await page.getByRole('button', { name: 'Split at the playhead (S)' }).click();
  await expect(clips(page)).toHaveCount(3);
  await page.getByRole('button', { name: 'Undo Split' }).click();
  await expect(clips(page)).toHaveCount(2);
  await page.keyboard.press('s');  // the key does what the button does
  await expect(clips(page)).toHaveCount(3);

  // the playhead's line, held halfway down the timeline, follows the pointer; a click on a clip jumps there and chooses it
  const line = (await page.locator('.reel-playhead').boundingBox())!, lanes = (await clips(page).first().boundingBox())!;
  await page.mouse.move(line.x + line.width / 2 + 4, lanes.y + lanes.height / 2);
  await page.mouse.down();
  await page.mouse.move(lanes.x + 92, lanes.y + lanes.height / 2, { steps: 4 });
  await page.mouse.up();
  await expect(page.getByRole('textbox', { name: 'Go to a time' })).toHaveValue('0:01.04');
  await expect(clips(page)).toHaveCount(3);
  await page.mouse.click(lanes.x + 30, lanes.y + 10);
  await expect(page.getByRole('textbox', { name: 'Go to a time' })).toHaveValue('0:00.04');
  await expect(clips(page).first()).toHaveAttribute('aria-pressed', 'true');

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

test('clips are split, duplicated, moved together and brought back from their menu', async ({ page, request }) => {
  await twoVideos(request);
  await page.goto('/#tab=editor');
  await page.getByRole('button', { name: 'New project' }).click();
  const picker = page.getByRole('dialog', { name: 'Add media' });
  await picker.locator('[aria-pressed]').nth(0).click();
  await picker.getByRole('button', { name: 'Add', exact: true }).click();
  await expect(clips(page)).toHaveCount(1);
  const pick = async (n: number, name: string) => { await clips(page).nth(n).click({ button: 'right' }); await page.getByRole('menuitem', { name }).click(); };
  await pick(0, 'Split here');
  await expect(clips(page)).toHaveCount(2);
  await pick(1, 'Duplicate');
  await expect(clips(page)).toHaveCount(3);
  // the last two moved together: they stay as far apart as they were
  await clips(page).nth(1).click();
  await clips(page).nth(2).click({ modifiers: ['Control'] });
  const [b, c] = [(await clips(page).nth(1).boundingBox())!, (await clips(page).nth(2).boundingBox())!];
  await page.mouse.move(c.x + 40, c.y + 20); await page.mouse.down(); await page.mouse.move(c.x + 160, c.y + 20, { steps: 5 }); await page.mouse.up();
  await expect.poll(async () => Math.round((await clips(page).nth(1).boundingBox())!.x - b.x)).toBeGreaterThan(100);
  expect(Math.round((await clips(page).nth(2).boundingBox())!.x - (await clips(page).nth(1).boundingBox())!.x)).toBe(Math.round(c.x - b.x));
  // the gap they left is closed from the empty place
  await page.mouse.click(b.x + 20, b.y + 20, { button: 'right' });
  await page.getByRole('menuitem', { name: 'Close the gap' }).click();
  await expect.poll(async () => Math.round((await clips(page).nth(1).boundingBox())!.x)).toBe(Math.round(b.x));
});

test('music from this computer, a title, a fade, the cut tool, a typed time, zoom around the pointer and the order of tracks', async ({ page, request }) => {
  await twoVideos(request);
  await page.goto('/#tab=editor');
  await page.getByRole('button', { name: 'New project' }).click();
  const picker = page.getByRole('dialog', { name: 'Add media' });
  await picker.locator('[aria-pressed]').nth(0).click();
  await picker.getByRole('button', { name: 'Add', exact: true }).click();
  await expect(clips(page)).toHaveCount(1);
  const add = async (what: string) => { await page.getByRole('button', { name: 'Add at the playhead' }).click(); await page.getByRole('menuitem', { name: what }).click(); };
  const settings = page.getByRole('complementary', { name: 'Settings' }), heads = page.locator('.reel-head strong');

  // a time typed: the playhead goes there
  const time = page.getByRole('textbox', { name: 'Go to a time' });
  await time.click();
  await page.keyboard.type('1');
  await page.keyboard.press('Enter');
  await expect(time).toHaveValue('0:01.00');

  // a file that is no sound says so; a sound is kept, and goes from the playhead to the end of the video
  await add('Music or a sound…');
  const sounds = page.getByRole('dialog', { name: 'Music and sounds' });
  await sounds.getByLabel('Sound files').setInputFiles({ name: 'notes.txt', mimeType: 'text/plain', buffer: Buffer.from('nothing') });
  await expect(sounds.getByRole('alert')).toHaveText('This file is not a sound that can be played.');
  await sounds.getByLabel('Sound files').setInputFiles({ name: 'song.wav', mimeType: 'audio/wav', buffer: wav(20) });
  await sounds.getByRole('button', { name: /^song.*0:20$/ }).first().click();
  const song = clips(page).filter({ hasText: 'song' }), video = clips(page).filter({ hasNotText: /song|Title|The end/ });
  await expect(song).toHaveCount(1);
  const [a, b] = [(await song.boundingBox())!, (await video.first().boundingBox())!];
  expect(Math.round(a.x - b.x)).toBe(60);
  expect(Math.abs(a.x + a.width - b.x - b.width)).toBeLessThan(2);

  // a title: on a track over the video, its words in the settings, and what is under it still seen
  await add('Title');
  await expect(clips(page).filter({ hasText: 'Title' })).toHaveCount(1);
  await expect(heads.first()).toHaveText('V2');
  await settings.getByRole('textbox', { name: 'Text' }).fill('The end');
  await settings.getByRole('textbox', { name: 'Text' }).blur();
  const title = clips(page).filter({ hasText: 'The end' });
  await expect(title).toHaveCount(1);
  // faded in by dragging its corner
  const corner = (await title.locator('.reel-fade[data-side=fade_in]').boundingBox())!;
  await page.mouse.move(corner.x + 6, corner.y + 6); await page.mouse.down(); await page.mouse.move(corner.x + 36, corner.y + 6, { steps: 4 }); await page.mouse.up();
  await expect(settings.locator('.reel-slider').filter({ hasText: 'Fade in' }).locator('output')).toHaveText(/^0\.5/);

  // cut where it is clicked, until the tool is put away
  await page.getByRole('button', { name: 'Cut where you click (X)' }).click();
  await video.last().click({ position: { x: 90, y: 40 } });
  await expect(clips(page)).toHaveCount(4);
  await page.keyboard.press('Escape');
  await expect(page.getByRole('button', { name: 'Cut where you click (X)' })).toHaveAttribute('aria-pressed', 'false');

  // the title's track put under the video's
  await page.getByRole('button', { name: 'More for V2' }).click();
  await page.getByRole('menuitem', { name: 'Move down' }).click();
  await expect.poll(async () => (await title.boundingBox())!.y - (await video.first().boundingBox())!.y).toBeGreaterThan(20);

  // zoomed with the wheel, what is under the pointer stays there
  const cut = async () => (await video.nth(1).boundingBox())!.x, wide = async () => (await video.nth(1).boundingBox())!.width, at = await cut(), before = await wide();
  await page.mouse.move(at, b.y + 30);
  await page.keyboard.down('Control'); await page.mouse.wheel(0, -240); await page.keyboard.up('Control');
  await expect.poll(wide).toBeGreaterThan(before * 1.1);
  expect(await page.locator('.reel-timeline').evaluate(el => el.getBoundingClientRect().right)).toBeLessThanOrEqual(page.viewportSize()!.width);  // it scrolls inside, and does not widen the editor
  expect(Math.abs(await cut() - at)).toBeLessThan(12);
  await expect(page.locator('img.reel-frame')).toBeVisible({ timeout: 20_000 });

  // a sound in use is not forgotten
  await add('Music or a sound…');
  await sounds.getByRole('button', { name: /^Delete song/ }).first().click();
  await expect(sounds.getByRole('alert')).toContainText('This sound is used in');
  await expect(sounds.getByRole('button', { name: /^song/ }).first()).toBeVisible();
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
  await expect(page).toHaveURL(/#tab=editor\/project_/);
  await expect(clips(page)).toHaveCount(2);
});

test('a link to a project that is gone says so, and leads back to the projects', async ({ page }) => {
  await page.goto('/#tab=editor&edit=project_gone');  // (as links were before work tabs)
  await expect(page.getByText('This project is not there any more.')).toBeVisible();
  await page.locator('.reel-loading').getByRole('button', { name: 'All projects' }).click();
  await expect(page).toHaveURL(/#tab=editor$/);
  await expect(page.getByRole('heading', { name: 'Video projects' })).toBeVisible();
});

const bar = (page: Page) => page.getByRole('banner').getByRole('tablist');
const project = async (request: APIRequestContext, name: string) => (await (await request.post('/api/x/editor/v1/projects', { data: { name, sources: [] } })).json()).project.id as string;

test('work tabs: each project has its own beside the fixed ones; going elsewhere keeps it, a reload too, its cross closes it', async ({ page, request }) => {
  const [a, b] = [await project(request, 'Harbour'), await project(request, 'A walk by the river at night')];
  await page.goto(`/#tab=editor/${a}`);
  const harbour = bar(page).getByRole('tab', { name: 'Harbour' }), river = bar(page).getByRole('tab', { name: /^A walk/ });
  await expect(harbour).toHaveAttribute('aria-selected', 'true');  // named as its project
  // the list of projects from it, then the other project: the same tab goes on, and Back turns it back
  await page.getByRole('button', { name: /All projects|Projects/ }).first().click();
  await expect(bar(page).getByRole('tab', { name: 'Video editor' })).toHaveAttribute('aria-selected', 'true');
  await expect(harbour).toHaveCount(0);
  await page.goBack();
  await expect(harbour).toHaveAttribute('aria-selected', 'true');
  await expect(bar(page).locator('[data-tab^=editor]')).toHaveCount(1);
  await page.goto(`/#tab=editor/${b}`);
  await expect(river).toHaveAttribute('aria-selected', 'true');
  await expect(harbour).toHaveAttribute('aria-selected', 'false');  // each its own
  if (process.env.SHOT) await page.screenshot({ path: '/tmp/work-tabs.png' });

  await bar(page).getByRole('tab', { name: 'Queue' }).click();
  await expect(river).toHaveAttribute('aria-selected', 'false');  // still there
  await page.reload();
  await expect(river).toBeVisible();
  await page.getByRole('button', { name: 'Video editor' }).click();  // its icon: the list of projects, whatever is open
  await expect(page).toHaveURL(/tab=editor$/);
  await river.click();
  await expect(page).toHaveURL(new RegExp(`tab=editor/${b}$`));
  await page.getByRole('button', { name: 'Close A walk by the river at night' }).click();
  await expect(river).toHaveCount(0);
  await expect(page).not.toHaveURL(/tab=editor\/project_/);
  // closed, not deleted
  expect((await (await request.get('/api/x/editor/v1/projects')).json()).some((p: { id: string }) => p.id === b)).toBe(true);
  for (const id of [a, b]) await request.delete(`/api/x/editor/v1/projects/${id}`);
});

test('on a phone, what is being worked on is behind one more button of the tab bar', async ({ page, request }) => {
  const [a, b] = [await project(request, 'Harbour'), await project(request, 'River')];
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto('/#tab=gallery');
  const tabs = page.getByRole('tablist', { name: 'Tabs', exact: true }), work = tabs.locator('[data-tab=work]');
  await expect(tabs).toBeVisible();
  await expect(work).toHaveCount(0);
  await page.goto(`/#tab=editor/${a}`);
  await expect(work).toContainText('Harbour');
  await page.goto(`/#tab=editor/${b}`);
  await expect(work).toContainText('River');
  await tabs.getByRole('tab', { name: 'Queue' }).click();
  await work.click();
  if (process.env.SHOT) await page.screenshot({ path: '/tmp/work-phone.png' });
  await page.getByRole('menu').getByText('Harbour', { exact: true }).click();
  await expect(page).toHaveURL(new RegExp(`tab=editor/${a}$`));
  await work.click();
  await page.getByRole('menu').getByText('Close Harbour').click();
  await expect(work).toContainText('River');
  for (const id of [a, b]) await request.delete(`/api/x/editor/v1/projects/${id}`);
});

test('Ctrl+Tab goes round the tabs of the bar, the work tabs too', async ({ page, request }) => {
  const id = await project(request, 'Harbour');
  // Ctrl+Tab is the page's only in the installed app (a browser keeps it for its own tabs): that, as the page sees it
  await page.addInitScript(() => {
    const real = window.matchMedia.bind(window);
    window.matchMedia = (q: string) => q.includes('display-mode: standalone') ? { ...real(q), matches: true, media: q } as MediaQueryList : real(q);
  });
  await page.goto(`/#tab=editor/${id}`);
  await expect(bar(page).getByRole('tab', { name: 'Harbour' })).toBeVisible();
  const n = await bar(page).getByRole('tab').count(), seen: (string | null)[] = [];
  const now = async () => new URLSearchParams((await page.evaluate(() => location.hash)).slice(1)).get('tab');
  for (let i = 0; i < n; i++) {
    const was = await now();
    await page.keyboard.press('Control+Tab');
    await expect.poll(now).not.toBe(was);
    seen.push(await now());
  }
  expect(new Set(seen).size).toBe(n);  // each once
  expect(seen[n - 1]).toBe(`editor/${id}`);  // round: back where it started
  await request.delete(`/api/x/editor/v1/projects/${id}`);
});
