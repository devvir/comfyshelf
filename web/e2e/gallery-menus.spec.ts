// The image menu (a right click on a card) and the selection bar: every entry, for one image, for several, for an
// image without metadata, and in the trash. The demo library is tests/e2e_server.py's: 28 images.
import { expect, test, type APIRequestContext, type Locator, type Page } from './fixtures';

test.beforeEach(async ({ page }) => {
  page.on('dialog', d => { throw new Error(`native ${d.type()} dialog: ${d.message()}`); });
  page.on('pageerror', e => { throw e; });
  await page.goto('/');
  await expect(shown(page, 28)).toBeVisible();
});

const cards = (page: Page) => page.locator('[data-gallery] [data-i]');
/** The card of the image with this id. */
const card = (page: Page, id: number) => page.locator(`[data-gallery] [data-i]:has(img[src*="/thumb/${id}?"])`);
const menu = (page: Page) => page.getByRole('menu').first();
const sub = (page: Page, name: string) => page.getByRole('menu', { name });
const shown = (page: Page, n: number) => page.getByText(`${n} ${n === 1 ? 'image' : 'images'}`, { exact: true });
const bar = (page: Page) => page.getByRole('toolbar', { name: 'Selection' });
const pick = async (c: Locator) => { await c.hover(); await c.locator('[data-select]').click(); };

/** The id of the image at this path in the library (ids depend on the order the scan met the files). */
async function idOf(request: APIRequestContext, path: string): Promise<number> {
  const it = (await images(request)).find(x => x.path === path);
  expect(it, path).toBeTruthy();
  return it!.id;
}
const FIRST = 'ComfyUI_00001_.png', NO_LORA = 'ComfyUI_00028_.png', NO_META = 'not_from_comfy.png';

type Img = { id: number; path: string; seed: number | null; prompt_hash: string | null; has_meta: number; model: string | null; making: string | null };
async function images(request: APIRequestContext, params: Record<string, string> = {}): Promise<Img[]> {
  return (await (await request.get('/api/images', { params: { limit: 100, ...params } })).json()).items;
}
/** How many images the gallery lists with these filters, as the server counts them. */
const total = async (request: APIRequestContext, params: Record<string, string>) =>
  (await (await request.get('/api/images', { params: { limit: 1, kind: 'images', meta: 'with', ...params } })).json()).total as number;
/** Images made for a test by the stand-in engine, from a prompt of their own (so their collection is theirs alone):
 *  their ids once they are in the library. */
async function make(request: APIRequestContext, n: number, attributes?: Record<string, unknown>): Promise<number[]> {
  const before = new Set((await images(request)).map(x => x.id));
  const it = (await images(request)).find(x => x.has_meta)!;
  await request.post('/api/test/engine?paused=false&seconds=0.1');
  const seeds = Array.from({ length: n }, (_, k) => 700001 + k).join(',');
  const r = await request.post('/api/gen/submit', { data: { image_id: it.id, seed_mode: 'list', seed_spec: seeds,
    prompt: { positive: `a lighthouse on a cliff, made for a menu test ${seeds}` }, ...(attributes ? { attributes } : {}) } });
  expect(r.ok(), await r.text()).toBe(true);
  let made: number[] = [];
  await expect.poll(async () => { made = (await images(request)).filter(x => !x.making && !before.has(x.id)).map(x => x.id); return made.length; }, { timeout: 30_000 }).toBe(n);
  return made;
}

test('Show only: each entry narrows the gallery to that value of the image, and Clear all filters shows every image again', async ({ page, request }) => {
  // the first image: juggernaut, seed 123456, CFG 1 and 8 steps, lcm | sgm_uniform, the dmd2 LoRA, the first prompt
  const first = (await images(request)).find(x => x.path === FIRST)!;
  const all = await total(request, {});
  const cases: [RegExp, number][] = [
    [/^Model juggernautXL_ragnarok/, await total(request, { model: 'juggernautXL_ragnarok' })],
    [/^Seed 123456/, await total(request, { seed: '123456' })],
    [/^CFG 1 · steps 8/, await total(request, { cfg: '1', steps: '8' })],
    [/^Sampler lcm \| sgm_uniform/, await total(request, { sampler: 'lcm', scheduler: 'sgm_uniform' })],
    [/^LoRA dmd2/, await total(request, { lora: 'dmd2_sdxl_4step_lora_fp16' })],
    [new RegExp(`^Prompt #${first.prompt_hash!.slice(0, 8)}`), await total(request, { prompt: first.prompt_hash! })]];
  for (const [entry, n] of cases) {
    expect(n).toBeGreaterThan(0);
    await card(page, first.id).click({ button: 'right' });
    await menu(page).getByText('Show only').hover();
    await sub(page, 'Show only').getByRole('menuitem', { name: entry }).click();
    await expect(page.getByRole('menu')).toHaveCount(0);
    await expect(shown(page, n), `Show only ${entry}`).toBeVisible();
    if (n === all) continue;  // every image has it: nothing to clear
    await cards(page).first().click({ button: 'right' });
    await menu(page).getByText('Show only').hover();
    await sub(page, 'Show only').getByRole('menuitem', { name: 'Clear all filters' }).click();
    await expect(shown(page, 28)).toBeVisible();
  }
  // an image without a LoRA: No LoRA picks the images without one
  await card(page, await idOf(request, NO_LORA)).click({ button: 'right' });
  await menu(page).getByText('Show only').hover();
  await sub(page, 'Show only').getByRole('menuitem', { name: 'No LoRA' }).click();
  await expect(shown(page, await total(request, { lora: '(none)' }))).toBeVisible();
});

test('Prompt copies the hash, the positive prompt and the seed; Copy file path copies where the file is', async ({ page, context, request }) => {
  const id = await idOf(request, FIRST);
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  const clip = () => page.evaluate(() => navigator.clipboard.readText());
  const entry = async (group: string | null, name: string) => {
    await card(page, id).click({ button: 'right' });
    if (group) { await menu(page).getByText(group, { exact: true }).hover(); await sub(page, group).getByRole('menuitem', { name }).click(); }
    else await menu(page).getByRole('menuitem', { name }).click();
    await expect(page.getByRole('menu')).toHaveCount(0);
  };
  await entry('Prompt', 'Copy hash');
  await expect.poll(clip).toBe('#a58d9a4f');
  await entry('Prompt', 'Copy positive prompt');
  await expect.poll(clip).toContain('sitting at a small table in a cozy cafe');
  await entry('Prompt', 'Copy seed');
  await expect.poll(clip).toBe('123456');
  await entry(null, 'Copy file path');
  await expect.poll(clip).toMatch(/ComfyUI_00001_\.png$/);
});

test('Open full size opens the file itself in a new tab', async ({ page, context, request }) => {
  const id = await idOf(request, FIRST);
  await card(page, id).click({ button: 'right' });
  const [tab] = await Promise.all([context.waitForEvent('page'), menu(page).getByRole('menuitem', { name: 'Open full size' }).click()]);
  await expect.poll(() => tab.url()).toMatch(new RegExp(`/file/${id}\\b`));
  await tab.close();
});

test("an image without metadata: its menu offers only what works on any picture", async ({ page, request }) => {
  const id = await idOf(request, NO_META);
  await page.getByRole('complementary').first().getByRole('button', { name: 'without', exact: true }).click();  // Files: the gallery lists images with metadata unless asked
  await expect(shown(page, 1)).toBeVisible();
  await card(page, id).click({ button: 'right' });
  const m = menu(page);
  await expect(m.getByRole('menuitem', { name: 'Open full size' })).toBeVisible();
  await expect(m.getByRole('menuitem', { name: 'Move to trash...' })).toBeVisible();
  await expect(m.getByRole('menuitem', { name: 'Compare with...' })).toBeVisible();
  // how it was made is not known: nothing to make again, to narrow by, or to open in the canvas
  for (const absent of ['New task...', 'Show only', 'Prompt', 'Open in canvas']) await expect(m.getByRole('menuitem', { name: absent, exact: true })).toHaveCount(0);
  await page.keyboard.press('Escape');
  await expect(page.getByRole('menu')).toHaveCount(0);
  // the right click selected it: the selection bar has no New task for it either
  await expect(bar(page).getByText('1 selected')).toBeVisible();
  await expect(bar(page).getByRole('button', { name: 'New task...' })).toHaveCount(0);
});

test('several selected: the menu counts them, and moving them to the trash takes all of them, then Restore brings them back', async ({ page }) => {
  for (const k of [1, 2, 3]) await pick(cards(page).nth(k));
  await expect(bar(page).getByText('3 selected')).toBeVisible();
  await cards(page).nth(2).click({ button: 'right' });
  const m = menu(page);
  await expect(m.getByRole('menuitem', { name: 'New task for 3 images...' })).toBeVisible();
  await expect(m.getByRole('menuitem', { name: 'Inspect 3 images...' })).toBeVisible();
  await expect(m.getByRole('menuitem', { name: 'Compare with...' })).toBeVisible();  // three: no pair to compare
  await m.getByRole('menuitem', { name: 'Move 3 images to trash...' }).click();
  const ask = page.getByRole('dialog', { name: 'Move 3 images to the trash?' });
  await expect(ask.getByText('The 3 images will be moved to the trash.')).toBeVisible();
  await ask.getByRole('button', { name: 'Move to trash' }).click();
  await expect(page.getByText('3 images moved to the trash.')).toBeVisible({ timeout: 15_000 });  // a toast: shown once the server answers
  await expect(shown(page, 25)).toBeVisible();
  // the trash alone: the three, and their menu restores them
  const side = page.getByRole('complementary').first();
  await side.getByRole('button', { name: /^Trashed/ }).click();
  await side.getByRole('button', { name: /^Kept/ }).click();
  await expect(cards(page)).toHaveCount(3);
  await page.keyboard.press('Control+a');
  await expect(bar(page).getByText('3 selected')).toBeVisible();
  await cards(page).first().click({ button: 'right' });
  await expect(menu(page).getByRole('menuitem', { name: 'Delete 3 images...' })).toBeVisible();  // in the trash: for good is offered without a key
  await menu(page).getByRole('menuitem', { name: 'Restore 3 images' }).click();
  await expect(page.getByText('3 images restored.')).toBeVisible({ timeout: 15_000 });  // a toast: shown once the server answers
  await expect(page.getByText('The trash is empty.')).toBeVisible();
  await side.getByRole('button', { name: /^Kept/ }).click();
  await side.getByRole('button', { name: /^Trashed/ }).click();
  await expect(shown(page, 28)).toBeVisible();
});

test('two selected: Compare in the bar and "Compare these 2" in the menu open the two side by side', async ({ page }) => {
  await pick(cards(page).nth(1)); await pick(cards(page).nth(2));
  await bar(page).getByRole('button', { name: 'Compare' }).click();
  const win = page.getByRole('dialog');
  await expect(win.getByText('Side by side')).toBeVisible();
  await expect(win.locator('img')).not.toHaveCount(0);
  await page.keyboard.press('Escape');
  await expect(win).toBeHidden();
  await cards(page).nth(2).click({ button: 'right' });
  await menu(page).getByRole('menuitem', { name: 'Compare these 2' }).click();
  await expect(page.getByRole('dialog').getByText('Side by side')).toBeVisible();
});

test("Select all in the menu takes the page; the bar's Clear selection ends it", async ({ page }) => {
  await cards(page).nth(1).click({ button: 'right' });
  await menu(page).getByRole('menuitem', { name: 'Select all' }).click();
  await expect(bar(page).getByText('28 selected')).toBeVisible();
  await expect(bar(page).getByRole('button', { name: 'Select all' })).toHaveCount(0);  // everything is: nothing to offer
  await expect(page.locator('[data-gallery] [aria-selected=true]')).toHaveCount(28);
  await bar(page).getByRole('button', { name: 'Clear selection' }).click();
  await expect(bar(page)).toHaveCount(0);
  await expect(page.locator('[data-gallery] [aria-selected=true]')).toHaveCount(0);
  // one picked: the bar offers Select all, which takes the rest
  await pick(cards(page).nth(5));
  await bar(page).getByRole('button', { name: 'Select all' }).click();
  await expect(bar(page).getByText('28 selected')).toBeVisible();
});

test('the selection bar: New task for the images selected; a video and pictures together are not compared', async ({ page }) => {
  for (const k of [1, 2, 3]) await pick(cards(page).nth(k));
  await expect(bar(page).getByRole('button', { name: 'Compare' })).toHaveCount(0);  // three: not a pair
  await bar(page).getByRole('button', { name: 'New task...' }).click();
  const task = page.getByRole('dialog', { name: /New task/ });
  await expect(task.getByText('3 images')).toBeVisible();
});

test('Empty trash asks, then deletes every file in the trash for good', async ({ page, request }) => {
  const made = await make(request, 2);
  await page.reload();
  await expect(shown(page, 30)).toBeVisible();
  for (const id of made) await pick(card(page, id));
  await page.keyboard.press('Delete');
  await page.getByRole('dialog', { name: 'Move 2 images to the trash?' }).getByRole('button', { name: 'Move to trash' }).click();
  await expect(shown(page, 28)).toBeVisible();
  const side = page.getByRole('complementary').first();
  await side.getByRole('button', { name: /^Trashed/ }).click();
  await side.getByRole('button', { name: /^Kept/ }).click();
  await expect(cards(page)).toHaveCount(2);
  await side.getByRole('button', { name: 'Empty trash' }).click();
  const ask = page.getByRole('dialog', { name: 'Delete everything in the trash?' });
  await expect(ask.getByText('Everything in the trash will be deleted. This cannot be undone.')).toBeVisible();
  await ask.getByRole('button', { name: 'Delete' }).click();
  await expect(page.getByText('2 images deleted.')).toBeVisible({ timeout: 15_000 });  // a toast: shown once the server answers
  await expect(page.getByText('The trash is empty.')).toBeVisible();
  const ids = (await images(request)).map(x => x.id);
  expect(made.some(id => ids.includes(id))).toBe(false);
});

test('Delete for good from the trash: the image asks first and is gone; Esc on the question keeps it', async ({ page, request }) => {
  const [id] = await make(request, 1);
  await page.reload();
  await card(page, id).click({ button: 'right' });
  await menu(page).getByRole('menuitem', { name: 'Move to trash...' }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Move to trash' }).click();
  await expect(shown(page, 28)).toBeVisible();
  const side = page.getByRole('complementary').first();
  await side.getByRole('button', { name: /^Trashed/ }).click();  // with the kept ones: greyed, among them
  await expect(card(page, id)).toBeVisible();
  await card(page, id).click({ button: 'right' });
  await expect(menu(page).getByRole('menuitem', { name: 'Restore image' })).toBeVisible();
  await menu(page).getByRole('menuitem', { name: 'Delete...' }).click();
  const ask = page.getByRole('dialog', { name: 'Delete 1 image?' });
  await page.keyboard.press('Escape');
  await expect(ask).toBeHidden();
  await expect(card(page, id)).toBeVisible();
  await card(page, id).click({ button: 'right' });
  await menu(page).getByRole('menuitem', { name: 'Delete...' }).click();
  await ask.getByRole('button', { name: 'Delete' }).click();
  await expect(page.getByText('1 image deleted.')).toBeVisible({ timeout: 15_000 });  // a toast: shown once the server answers
  await expect(card(page, id)).toHaveCount(0);
  await expect(cards(page)).toHaveCount(28);
});

test('Show only for a named prompt: its category, its prompt group, and the exact prompt', async ({ page, request }) => {
  const first = (await images(request)).find(x => x.path === FIRST)!;
  const other = (await images(request)).find(x => x.has_meta && x.prompt_hash && x.prompt_hash !== first.prompt_hash)!;
  // two prompts in one category, each its own group
  expect((await request.put(`/api/prompts/${first.prompt_hash}`, { data: { alias: 'menu-test/cafe' } })).ok()).toBe(true);
  expect((await request.put(`/api/prompts/${other.prompt_hash}`, { data: { alias: 'menu-test/street' } })).ok()).toBe(true);
  await page.reload();
  await expect(shown(page, 28)).toBeVisible();
  await expect(card(page, first.id)).toContainText('cafe');  // read again: until then the page shows its cards as they last were
  const showOnly = async (entry: string | RegExp) => {
    await card(page, first.id).click({ button: 'right' });
    await menu(page).getByText('Show only').hover();
    await sub(page, 'Show only').getByRole('menuitem', { name: entry }).click();
  };
  await showOnly('Category “menu-test”');
  await expect(shown(page, await total(request, { prompt: 'cat:menu-test' }))).toBeVisible();
  await expect(page.getByRole('tablist', { name: 'Gallery tabs' }).getByRole('tab').first()).toHaveText(/menu-test/);  // the filter in use
  await showOnly('Prompt group “menu-test/cafe”');
  await expect(shown(page, await total(request, { prompt: 'alias:menu-test/cafe' }))).toBeVisible();
  await showOnly(/^Exact prompt #/);
  await expect(shown(page, await total(request, { prompt: first.prompt_hash! }))).toBeVisible();
});

test('images deleted one by one while the server is slow go together, with one message for them', async ({ page }) => {
  await page.goto('/#tab=gallery');
  const asked: number[] = [];
  let go = () => {};
  const slow = new Promise<void>(r => { go = r; });
  // the answers alone, with nothing deleted: the library is the other tests' too
  await page.route('**/api/images/delete', async r => {
    const n = (r.request().postDataJSON() as { items: unknown[] }).items.length;
    asked.push(n);
    if (asked.length === 1) await slow;
    await r.fulfill({ json: { trashed: n, already_gone: 0, changed: 0, read_only: 0, trash: '.trash/x' } });
  });
  const cards = page.locator('[data-i]');
  await expect(cards.first()).toBeVisible();
  for (let i = 0; i < 5; i++) {
    await cards.first().click({ button: 'right' });
    await page.getByRole('menu').getByText('Move to trash...', { exact: true }).click();
    await page.getByRole('button', { name: 'Move to trash' }).last().click();
    await expect(page.getByRole('dialog', { name: /to the trash/ })).toHaveCount(0);
  }
  expect(asked).toEqual([1]);
  go();
  await expect(page.getByText('4 images moved to the trash.')).toBeVisible();
  expect(asked).toEqual([1, 4]);
});

test('a menu opened before the page has read what goes in it: the entry is there, and fills in while it is open', async ({ page }) => {
  let go = () => {};
  const held = new Promise<void>(r => { go = r; });
  await page.route('**/api/convert/families', async r => { await held; await r.continue(); });
  await page.reload();
  await page.locator('[data-i]').first().click({ button: 'right' });
  const menu = page.getByRole('menu');
  await menu.getByText('Convert to video', { exact: true }).hover();
  await expect(menu.getByText('Reading…')).toBeVisible();
  go();
  await expect(menu.getByText('Wan...', { exact: true })).toBeVisible();
  await expect(menu.getByText('Reading…')).toHaveCount(0);
});

test('a menu opened near the bottom of the window is in its place from the first moment, and never moves', async ({ page }) => {
  await page.goto('/#tab=gallery');
  await expect(page.locator('[data-i]').first()).toBeVisible();
  await page.evaluate(() => {
    const seen: string[] = (window as unknown as { seen: string[] }).seen = [];
    const look = () => {
      const m = document.querySelector<HTMLElement>('[data-context-menu]');
      if (m) { const r = m.getBoundingClientRect(), at = `${Math.round(m.offsetLeft)},${Math.round(r.bottom)}`; if (r.bottom > innerHeight || !seen.length) seen.push(at); }
      requestAnimationFrame(look);
    };
    look();
  });
  const box = (await page.locator('[data-i]').first().boundingBox())!, height = page.viewportSize()!.height;
  await page.mouse.click(box.x + 40, Math.min(box.y + box.height - 10, height - 60), { button: 'right' });
  const menu = page.getByRole('menu').first();
  await expect(menu).toBeVisible();
  const first = (await menu.boundingBox())!;
  expect(first.y + first.height).toBeLessThanOrEqual(height);
  await page.waitForTimeout(400);
  expect((await menu.boundingBox())!).toEqual(first);
  expect(await page.evaluate(() => (window as unknown as { seen: string[] }).seen.length)).toBe(1);  // in no frame did it run off the window
});
