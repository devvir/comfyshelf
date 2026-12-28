// The page in a real browser against a real server (tests/e2e_server.py: 28 demo images with metadata, a
// stand-in ComfyUI whose queue holds still). Each test leaves the server as it found it.
import { answered, expect, reaches, reloadList, settledBox, test, type Locator, type Page, menu as openMenu } from './fixtures';

test.beforeEach(async ({ page }) => {
  page.on('dialog', d => { throw new Error(`native ${d.type()} dialog: ${d.message()}`); });  // confirmations are the app's own
  page.on('pageerror', e => { throw e; });
  await page.goto('/');
  await expect(page.getByText('28 images')).toBeVisible();
});


const cards = (page: Page) => page.locator('[data-i]');
const menu = (page: Page) => page.getByRole('menu');
/** A click on a card's picture: its side panel. */
const details = async (card: Locator) => { await card.click({ position: { x: 24, y: 24 } }); };
/** A card's Select button (shown in its corner on hover): the card added to the selection, or taken out. */
const pick = async (card: Locator, o: { modifiers?: ('Shift')[] } = {}) => {
  if (o.modifiers) return card.click({ position: { x: 24, y: 24 }, ...o });  // with Shift held the button is out of the way: the click on the card selects
  await card.hover(); await card.locator('[data-select]').click();
};
/** The gallery's count, alone: the sidebar's note ("28 images, 27 with metadata") holds the same words, and while
 * its counts are read again it can show the number the gallery is waited for. */
const shown = (page: Page, n: number) => page.getByText(`${n} ${n === 1 ? "image" : "images"}`, { exact: true });

test("the side panel's picture, zoomed: a press outside the menu closes it; a submenu's entries still work", async ({ page }) => {
  await details(cards(page).first());
  const pic = page.getByRole('complementary', { name: 'Details' }).locator('img[data-main]');
  await expect(pic).toBeVisible();
  const box = (await pic.boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.wheel(0, -400);
  await pic.click({ button: 'right' });
  await expect(menu(page)).toBeVisible();
  await page.mouse.click(box.x + 10, box.y + 10);  // the picture pans: the press is the picture's
  await expect(menu(page)).toBeHidden();
  await pic.click({ button: 'right' });
  await menu(page).first().getByText('Show only').hover();
  const sub = page.getByRole('menu', { name: 'Show only' });
  await expect(sub).toBeVisible();
  await sub.getByRole('menuitem').first().click();
  await expect(menu(page)).toHaveCount(0);
  await expect(shown(page, 28)).toHaveCount(0);  // the entry ran: the gallery narrowed to what was picked
});

test('the live preview takes Esc while it is the last thing used: just opened, or clicked', async ({ page }) => {
  const pill = page.getByTitle('Show the live preview'), pv = page.getByLabel('Live preview');
  await pill.click();
  await expect(pv).toBeVisible();
  await page.keyboard.press('Escape');  // just opened: Esc is its
  await expect(pv).toBeHidden();
  await pill.click();
  await details(cards(page).first());  // something else: the side panel's now
  await page.keyboard.press('Escape');
  await expect(page.getByRole('complementary', { name: 'Details' })).toHaveCount(0);
  await expect(pv).toBeVisible();
  await pv.locator('header').click();  // clicked: its again
  await page.keyboard.press('Escape');
  await expect(pv).toBeHidden();
  // as it was left, also after a reload: minimised stays minimised (even with jobs of yours running), open stays open
  await page.getByRole('tab', { name: /^Queue/ }).click();
  await page.reload();
  await expect(pill).toBeVisible();
  await expect(pv).toBeHidden();
  await pill.click();
  await page.reload();
  await expect(pv).toBeVisible();
});

test("the side panel: a value's filter icon adds it to the filters (said so); the full graph is copied whole", async ({ page, context }) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  await details(cards(page).first());
  const panel = page.getByRole('complementary', { name: 'Details' });
  await panel.getByRole('button', { name: 'Add to filters' }).first().click();
  await expect(page.getByText(/added to the .+ filter\./)).toBeVisible();
  await panel.getByRole('button', { name: 'Add to filters' }).first().click();  // again: nothing to add, and said so
  await expect(page.getByText(/The .+ filter already includes/)).toBeVisible();
  await panel.getByRole('button', { name: '▸ File' }).click();  // its part, folded at first
  await panel.locator('[aria-label="Copy graph"]').click();
  await expect(page.getByText('Graph copied')).toBeVisible();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toContain('"class_type"');
});

test('deleting the side panel\'s image moves it on to the next one; the last one: to the one before', async ({ page, request }) => {
  const panel = page.getByRole('complementary', { name: 'Details' });
  const idOf = (src: string | null) => (src ?? '').match(/\/(?:thumb|file)\/(\d+)/)?.[1];
  const inPanel = async () => idOf(await panel.locator('img[data-main]').getAttribute('src'));
  const card = async (i: number) => idOf(await cards(page).nth(i).locator('img').getAttribute('src'));
  await details(cards(page).nth(1));
  await expect(panel).toBeVisible();
  const next = await card(2);
  await page.keyboard.press('Delete');
  await page.getByRole('dialog').getByRole('button', { name: 'Move to trash' }).click();
  await expect(shown(page, 27)).toBeVisible();
  await expect.poll(inPanel).toBe(next);  // the next image, as → would show
  const before = await card(25), last = await card(26);
  await page.keyboard.press('Escape');  // the panel covers the last card: closed, then the card opens it
  await details(cards(page).last());
  await expect.poll(inPanel).toBe(last);
  await page.keyboard.press('Delete');
  await page.getByRole('dialog').getByRole('button', { name: 'Move to trash' }).click();
  await expect(shown(page, 26)).toBeVisible();
  await expect.poll(inPanel).toBe(before);  // the last one: the one before it, as ←
  const trashed = (await (await request.get('/api/images', { params: { meta: 'trash' } })).json()).items.map((x: { id: number }) => x.id);
  await request.post('/api/images/restore', { data: { ids: trashed } });  // as it was
});

test('a card opens in the side panel', async ({ page }) => {
  await details(cards(page).first());
  const panel = page.getByRole('complementary');
  await expect(panel.getByText('juggernautXL_ragnarok').first()).toBeVisible();
  await expect(panel.getByText(/sgm_uniform/).first()).toBeVisible();
});

test('the cards are reached with the keyboard alone: focus on one, the arrows move it, Enter opens it', async ({ page }) => {
  const list = page.getByRole('listbox', { name: 'Gallery' });
  await expect(list.getByRole('option')).toHaveCount(28);
  await cards(page).first().focus();
  await page.keyboard.press('Shift+Tab');
  await page.keyboard.press('Tab');  // onto the first card, with Tab: it is the current one
  await expect(cards(page).first()).toBeFocused();
  await page.keyboard.press('ArrowRight');
  await expect(cards(page).nth(1)).toBeFocused();
  await expect(cards(page).nth(1)).toHaveAttribute('data-current', 'true');
  await page.keyboard.press('Shift+ArrowRight');
  await expect(list.locator('[aria-selected=true]')).not.toHaveCount(0);
  await page.keyboard.press('Enter');
  await expect(page.getByRole('complementary', { name: 'Details' })).toBeVisible();
});

test('the Size slider follows the card size however it is changed (Ctrl+wheel too)', async ({ page }) => {
  const size = page.getByRole('slider', { name: 'Card size' });
  const before = Number(await size.getAttribute('aria-valuenow'));
  await cards(page).first().hover();
  await page.keyboard.down('Control'); await page.mouse.wheel(0, -100); await page.keyboard.up('Control');
  await expect(size).toHaveAttribute('aria-valuenow', String(before + 20));
  await page.keyboard.down('Control'); await page.mouse.wheel(0, 100); await page.keyboard.up('Control');
  await expect(size).toHaveAttribute('aria-valuenow', String(before));
});

test('the option Enter would take is tinted, its text and count readable', async ({ page }) => {
  const box = page.getByRole('complementary').first().getByLabel('Search model');
  await box.click(); await box.pressSequentially('jugg');
  const on = page.locator('[data-combobox-selected]').first();
  await expect(on).toBeVisible();
  const [fg, bg] = await on.evaluate(e => [getComputedStyle(e).color, getComputedStyle(e).backgroundColor]);
  expect(fg).toBe('rgb(232, 235, 241)');  // the usual text, not white on the accent
  expect(bg).toMatch(/\/ 0\.2\d?\)$/);  // a tint of the accent
});

test('a number filter takes values and ranges as typed; Enter takes the first match; Shift+click picks several', async ({ page, request }) => {
  const side = page.getByRole('complementary').first();
  const seed = side.getByLabel('Search seed');
  await expect(side.getByPlaceholder('2-8,100,2300-2400')).toHaveCount(0);  // one box: ranges go in the search
  const items = (await (await request.get('/api/images', { params: { limit: 1000, meta: 'with' } })).json()).items as { seed: number | null }[];
  const seeds = [...new Set(items.map(x => x.seed).filter((x): x is number => x != null))].sort((a, b) => a - b);
  const count = (lo: number, hi: number) => items.filter(x => x.seed != null && x.seed >= lo && x.seed <= hi).length;
  await seed.fill(`${seeds[0]}-${seeds[0]}`);
  await expect(side.getByRole('option', { name: /as typed/ })).toBeVisible();  // matched or not, the text is offered
  await page.keyboard.press('Enter');
  await expect(side.getByRole('button', { name: `Remove ${seeds[0]}-${seeds[0]}` })).toBeVisible();
  await expect(page.getByText(`${count(seeds[0], seeds[0])} images`)).toBeVisible();
  await seed.fill('987654321');  // no image has it: nothing shows, which is fine
  await page.keyboard.press('Enter');
  await expect(page.getByText('No images match these filters')).toBeVisible();
  await side.getByRole('button', { name: 'Remove 987654321' }).click();
  // a value written whole: Enter takes it, the listed one, with no arrow or click
  await seed.fill(String(seeds[seeds.length - 1]));
  await page.keyboard.press('Enter');
  await expect(side.getByRole('button', { name: `Remove ${seeds[seeds.length - 1]}` })).toBeVisible();
  await side.getByRole('button', { name: `Remove ${seeds[seeds.length - 1]}` }).click();
  await expect(side.getByRole('button', { name: /^Remove / })).toHaveCount(0);
  // Shift+click: added, and the list stays open for more
  const model = side.getByLabel('Search model');
  await model.click();
  const opts = side.getByRole('option');
  await opts.nth(0).click({ modifiers: ['Shift'] });
  await expect(opts.nth(1)).toBeVisible();
  await opts.nth(1).click({ modifiers: ['Shift'] });
  await expect(side.getByRole('button', { name: /^Remove / })).toHaveCount(2);
  await page.keyboard.press('Escape');
  await expect(page.getByText('28 images')).toBeVisible();
});

test('a filter of something an image has several of matches any or all of the picked values, with the switch in its title', async ({ page, request }) => {
  const side = page.getByRole('complementary').first();
  const lora = side.locator('section').filter({ has: page.getByLabel('Search lora') });
  await expect(lora.getByRole('group', { name: 'Match' })).toBeVisible();
  await expect(side.locator('section').filter({ has: page.getByLabel('Search steps') }).getByRole('group', { name: 'Match' })).toHaveCount(0);  // one value per image: no switch
  await expect(lora.getByRole('button', { name: 'Any of them' })).toHaveAttribute('aria-pressed', 'true');  // the default
  let asked = 0;
  page.on('request', r => { if (/\/api\/(images|facets|prompt-nav)\b/.test(r.url())) asked++; });
  await lora.getByRole('button', { name: 'All of them' }).click();  // nothing picked: all or any shows the same, nothing is read again
  await lora.getByRole('button', { name: 'Any of them' }).click();
  await page.waitForTimeout(600);
  expect(asked).toBe(0);
  const items = (await (await request.get('/api/images', { params: { limit: 1000, meta: 'with' } })).json()).items as { loras: { name: string }[] }[];
  const name = items.find(x => x.loras.length)!.loras[0].name;
  const search = page.getByLabel('Search lora');
  await search.fill(name);
  await page.keyboard.press('Enter');
  await search.fill('no LoRA');
  await page.keyboard.press('Control+Enter');
  await expect(lora.getByRole('button', { name: /^Remove / })).toHaveCount(2);
  await expect(page.getByText('28 images')).toBeVisible();  // any: a LoRA, or none
  const box = await lora.getByRole('group', { name: 'Match' }).boundingBox();
  await lora.getByRole('button', { name: 'All of them' }).click();
  await expect(page.getByText('No images match these filters')).toBeVisible();  // all: both at once, which no image is
  expect(await lora.getByRole('group', { name: 'Match' }).boundingBox()).toEqual(box);  // it keeps its place
  await lora.getByRole('button', { name: 'clear' }).click();
  await expect(lora.getByRole('group', { name: 'Match' }).boundingBox()).resolves.toEqual(box);  // clear gone: still in place
  await lora.getByRole('button', { name: 'Any of them' }).click();
});

test('a filter narrows the gallery, clear brings it back; click replaces, Ctrl+click adds', async ({ page }) => {
  const side = page.getByRole('complementary').first();
  const model = side.getByLabel('Search model');
  await model.click();
  await side.getByRole('option', { name: /cyberrealisticXL_v60/ }).click();
  await expect(page.getByText('12 images')).toBeVisible();
  await expect(side.getByRole('button', { name: /Remove cyberrealisticXL_v60/ })).toBeVisible();  // its pill
  await model.fill('jugg');
  await side.getByRole('option', { name: /juggernautXL/ }).click({ modifiers: ['Control'] });  // added
  await expect(page.getByText('28 images')).toBeVisible();
  await model.fill('jugg');
  await side.getByRole('option', { name: /juggernautXL/ }).click();  // alone: only this one
  await expect(side.getByRole('button', { name: /Remove cyberrealisticXL_v60/ })).toHaveCount(0);
  await expect(page.getByText('16 images')).toBeVisible();
  await side.getByRole('button', { name: /Remove juggernautXL/ }).click();  // the pill's ×
  await expect(page.getByText('28 images')).toBeVisible();
  await model.fill('cyber');  // keyboard only: arrow to a match, Enter picks it
  await expect(side.getByRole('option', { name: /cyberrealisticXL_v60/ })).toBeVisible();
  await page.keyboard.press('ArrowDown');
  await page.keyboard.press('Enter');
  await expect(page.getByText('12 images')).toBeVisible();
});

test('a change made elsewhere (another tab, another device) shows here as it happens', async ({ page, request }) => {
  await expect(cards(page).first()).toBeVisible();
  const id = (await (await request.get('/api/images', { params: { limit: 1 } })).json()).items[0].id;  // the first card: newest first
  await request.post('/api/images/rate', { data: { ids: [id], stars: 2 } });  // not this page: the server tells it
  await expect(cards(page).first().getByText('★★', { exact: true })).toBeVisible();
  await request.post('/api/images/rate', { data: { ids: [id], stars: 0 } });
  await expect(cards(page).first().getByText('★★', { exact: true })).toHaveCount(0);
  // while it reads the change (slowed down here), the gallery stays usable: not dimmed, cards take clicks
  let held = 0;
  await page.route(/\/api\/images\?/, async r => { held++; await new Promise(f => setTimeout(f, 1500)); await r.continue(); });
  await request.post('/api/images/rate', { data: { ids: [id], stars: 3 } });
  await expect.poll(() => held).toBeGreaterThan(0);
  await page.waitForTimeout(500);  // well into the read
  expect(await page.locator('[data-gallery]').getAttribute('data-slow')).toBeNull();
  await cards(page).nth(1).click({ timeout: 300 });
  await expect(cards(page).nth(1)).toHaveAttribute('data-current', 'true');
  await expect(cards(page).first().getByText('★★★', { exact: true })).toBeVisible();
  await page.unroute(/\/api\/images\?/);
  await request.post('/api/images/rate', { data: { ids: [id], stars: 0 } });
});

test('the card menu, and its submenus open beside it', async ({ page }) => {
  await cards(page).first().click({ button: 'right' });
  const m = menu(page).first();
  await expect(m.getByText('New task...')).toBeVisible();
  await m.getByText('Show only').hover();
  const sub = page.getByRole('menu', { name: 'Show only' });
  await expect(sub).toBeVisible();
  const a = (await m.boundingBox())!, b = (await sub.boundingBox())!;
  expect(b.x >= a.x + a.width - 2 || b.x + b.width <= a.x + 2).toBe(true);  // beside the parent, not over it
  await sub.getByText('Clear all filters').hover();
  await page.keyboard.press('Escape');
});

test('delete asks in the app, Esc keeps the image', async ({ page }) => {
  await cards(page).first().click({ button: 'right' });
  await menu(page).getByText('Move to trash...').click();
  const dialog = page.getByRole('dialog');
  await expect(dialog.getByText('Move 1 image to the trash?')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(dialog).toBeHidden();
  await expect(page.getByText('28 images')).toBeVisible();
});

test('an image moved to the trash is listed there, and restored from there', async ({ page }) => {
  const side = page.getByRole('complementary').first();
  await cards(page).first().click({ button: 'right' });
  await menu(page).getByText('Move to trash...').click();
  await page.getByRole('dialog').getByRole('button', { name: 'Move to trash' }).click();
  await expect(shown(page, 27)).toBeVisible();
  // the trash alone: Trashed on, Kept off (three switches of their own)
  await side.getByRole('button', { name: 'Trashed 1' }).click();
  await expect(cards(page)).toHaveCount(28);  // kept and trashed together
  await side.getByRole('button', { name: /^Kept/ }).click();
  await expect(cards(page)).toHaveCount(1);
  await expect(side.getByRole('button', { name: 'Empty trash' })).toBeVisible();
  await cards(page).first().click({ button: 'right' });
  await menu(page).getByText('Restore image').click();
  await expect(cards(page)).toHaveCount(0);
  await side.getByRole('button', { name: 'Trashed' }).click();  // all three off: nothing, and the page says why
  await expect(page.getByText('Kept, Queued and Trashed are all off.')).toBeVisible();
  await side.getByRole('button', { name: /^Kept/ }).click();
  await expect(shown(page, 28)).toBeVisible();
  // made between two days: the dates narrow the gallery; clear brings it back
  await side.getByLabel('Generated from').fill('2000-01-01');
  await side.getByLabel('Generated to').fill('2000-01-02');
  await expect(page.getByText('No images match these filters')).toBeVisible();
  await page.getByRole('button', { name: 'Clear all filters' }).click();
  await expect(shown(page, 28)).toBeVisible();
});

test('queued cards selected together: their menu acts on every job, Cancel too', async ({ page, request }) => {
  const side = page.getByRole('complementary').first();
  const first = (await (await request.get('/api/images', { params: { limit: 1 } })).json()).items[0];
  await request.put('/api/queue/paused', { data: { paused: true } });
  const r = await (await request.post('/api/gen/submit', { data: { image_id: first.id, seed_mode: 'list', seed_spec: '9101-9103' } })).json();
  try {
    await side.getByRole('button', { name: /^Queued/ }).click();
    const queued = page.locator('[data-i][data-queued]');
    await expect(queued).toHaveCount(3);
    for (let i = 0; i < 3; i++) await pick(queued.nth(i));
    await queued.nth(1).click({ button: 'right' });
    await expect(menu(page).getByText('New task for 3 jobs...')).toBeVisible();
    await menu(page).getByText('Cancel 3 jobs...').click();
    await page.getByRole('dialog', { name: 'Cancel 3 jobs?' }).getByRole('button', { name: 'Cancel 3 jobs' }).click();
    await expect(queued).toHaveCount(0);
    await expect(page.getByText('3 jobs cancelled.')).toBeVisible();
  } finally {
    await request.post('/api/queue/cancel', { data: { ids: r.prompt_ids } });
    await request.put('/api/queue/paused', { data: { paused: false } });
  }
  await side.getByRole('button', { name: /^Queued/ }).click();
});

test('queued jobs are in the gallery as the images they will be; trashed images join it with a switch', async ({ page, request }) => {
  const side = page.getByRole('complementary').first();
  const first = (await (await request.get('/api/images', { params: { limit: 1 } })).json()).items[0];
  await request.put('/api/queue/paused', { data: { paused: true } });  // they wait in line
  const r = await (await request.post('/api/gen/submit', { data: { image_id: first.id, seed_mode: 'list', seed_spec: '9001-9002' } })).json();
  await expect(side.getByRole('button', { name: 'Queued 2' })).toBeVisible();  // waiting: shown when asked
  await expect(shown(page, 28)).toBeVisible();
  await side.getByRole('button', { name: /^Queued/ }).click();
  await expect(cards(page)).toHaveCount(30);  // the jobs' cards, among the images
  await expect(shown(page, 28)).toBeVisible();  // (they are not images: the count is the images')
  await expect(page.locator('[data-queued]').getByText('Queued', { exact: true })).toHaveCount(2);
  await details(page.locator('[data-i][data-queued]').first());  // its side panel: its settings, and no other job's picture
  await expect(page.getByRole('complementary', { name: 'Details' }).getByText('Queued', { exact: true })).toBeVisible();
  await expect(page.getByRole('complementary', { name: 'Details' }).locator('img[data-main]')).toHaveCount(0);
  await page.getByRole('complementary', { name: 'Details' }).getByText('Full graph').click();  // its whole workflow, as for an image
  await expect(page.getByRole('complementary', { name: 'Details' }).getByText(/"class_type"/).first()).toBeVisible();
  await page.keyboard.press('Escape');
  // its place in the queue, from its card: run first, then last
  const line = async () => (await (await request.get('/api/queue/ids')).json()).ids as string[];
  await page.locator('[data-i][data-queued]').last().click({ button: 'right' });
  await menu(page).getByText('Queue', { exact: true }).hover();
  await menu(page).getByText('Top', { exact: true }).click();
  await expect(page.getByText(/^(1 job moved to the top of the queue\.|Already at the top of the queue\.)$/)).toBeVisible();
  const moved = (await line())[0];
  await page.locator('[data-i][data-queued]').last().click({ button: 'right' });
  await menu(page).getByText('Queue', { exact: true }).hover();
  await menu(page).getByText('Bottom', { exact: true }).click();
  await expect.poll(async () => (await line()).at(-1)).toBe(moved);
  await page.locator('[data-queued]').first().click({ button: 'right' });  // cancelled from its card: gone from the gallery
  await menu(page).getByText('Cancel this job').click();
  await page.getByRole('dialog').getByRole('button', { name: 'Cancel job' }).click();
  await expect(page.locator('[data-i][data-queued]')).toHaveCount(1);
  await expect(cards(page)).toHaveCount(29);
  await pick(page.locator('[data-i][data-queued]'));  // Delete on a queued card: its job cancelled, as asked
  await page.keyboard.press('Delete');
  await page.getByRole('dialog', { name: 'Cancel 1 job?' }).getByRole('button', { name: 'Cancel 1 job' }).click();
  await expect(page.locator('[data-i][data-queued]')).toHaveCount(0);
  await expect(cards(page)).toHaveCount(28);
  await expect(page.getByText('1 job cancelled.')).toBeVisible();
  await side.getByRole('button', { name: /^Queued/ }).click();
  await expect(shown(page, 28)).toBeVisible();
  await request.post('/api/queue/cancel', { data: { ids: r.prompt_ids } });
  await request.put('/api/queue/paused', { data: { paused: false } });
  await expect(shown(page, 28)).toBeVisible();
  // a deleted image: with the rest, greyed, when Trashed is on; restored from there
  await cards(page).first().click({ button: 'right' });
  await menu(page).getByText('Move to trash...').click();
  await page.getByRole('dialog').getByRole('button', { name: 'Move to trash' }).click();
  await expect(shown(page, 27)).toBeVisible();
  await side.getByRole('button', { name: /^Trashed/ }).click();
  await expect(shown(page, 28)).toBeVisible();
  const gone = page.locator('[data-i][data-trashed]');
  await expect(gone).toHaveCount(1);
  await details(gone);  // its side panel: greyed too
  await expect(page.getByRole('complementary', { name: 'Details' }).locator('[data-trashed] img[data-main]')).toBeVisible();
  await page.keyboard.press('Escape');
  await gone.click({ button: 'right' });
  await menu(page).getByText('Restore image').click();
  await expect(gone).toHaveCount(0);
  await side.getByRole('button', { name: /^Trashed/ }).click();
  await expect(shown(page, 28)).toBeVisible();
});

test("settings are taste; Auto enhance's are a tool: a preset sets its page, a number field selects its value", async ({ page, request }) => {
  await openMenu(page, 'Settings');
  const settings = page.getByRole('dialog', { name: 'Settings' });
  await expect(settings.getByRole('tab', { name: 'Library' })).toBeVisible();
  await expect(settings.getByRole('tab', { name: 'Auto enhance' })).toHaveCount(0);
  await page.keyboard.press('Escape');
  await openMenu(page, 'Tools');
  await page.getByRole('navigation', { name: 'Sections' }).getByText('Auto enhance').click();
  const dialog = page.locator('main');
  await dialog.getByRole('combobox', { name: 'Preset' }).click();
  await page.getByRole('option', { name: 'CPU only' }).click();
  const best = dialog.getByRole('textbox', { name: 'Best of each batch' });
  await expect(best).toHaveValue('2');
  await best.focus();
  await page.keyboard.press('Shift+Tab');
  await page.keyboard.press('Tab');
  expect(await best.evaluate((el: HTMLInputElement) => [el.selectionStart, el.selectionEnd])).toEqual([0, 1]);
  await page.reload();
  const prefs = await (await request.get('/api/prefs')).json();
  expect(prefs.find((p: { key: string }) => p.key === 'auto.quality.best_n').value).toBe(2);
  await request.put('/api/prefs', { data: { key: 'auto.when.preset', value: 'gpu_fast' } });  // the defaults again
});

test("new task: the collection and tags are the prompt's, locked until the prompt is edited", async ({ page }) => {
  await cards(page).first().click({ button: 'right' });
  await menu(page).getByText('New task...').click();
  const dialog = page.getByRole('dialog');
  const coll = dialog.getByLabel('Collection', { exact: true });
  await expect(coll).toBeDisabled();
  await dialog.locator('textarea').first().fill('a prompt nobody has used yet');
  await expect(coll).toBeEnabled();
  await dialog.getByRole('button', { name: 'Close' }).first().click();
  await page.getByRole('button', { name: 'Discard' }).click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
});

test('a waiting job\'s side panel follows it when it starts: it stays open, on the image being made', async ({ page, request }) => {
  test.setTimeout(60_000);
  const all = async () => { const q = await (await request.get('/api/queue')).json(); return [...q.running.map((j: { id: string }) => j.id), ...(await (await request.get('/api/queue/ids')).json()).ids]; };
  await request.post('/api/queue/cancel', { data: { ids: await all() } });
  await request.put('/api/queue/paused', { data: { paused: true } });
  await request.post('/api/test/engine?paused=false&seconds=20');
  const it = (await (await request.get('/api/images', { params: { limit: 1 } })).json()).items[0];
  const r = await (await request.post('/api/gen/submit', { data: { image_id: it.id, seed_mode: 'list', seed_spec: '9101' } })).json();
  try {
    const side = page.getByRole('complementary').first(), panel = page.getByRole('complementary', { name: 'Details' });
    await side.getByRole('button', { name: /^Queued/ }).click();
    await details(page.locator('[data-i][data-queued]').first());
    await expect(panel.getByText('Queued', { exact: true })).toBeVisible();
    await request.put('/api/queue/paused', { data: { paused: false } });  // it starts: its card is now the image being made
    await expect(panel.getByText('Generating')).toBeVisible({ timeout: 15_000 });
    await expect(page.locator('[data-i][data-making][data-current]')).toHaveCount(1);
    // the preview closed: its pill says what the engine is doing
    await page.keyboard.press('Escape');
    const pv = page.getByLabel('Live preview'), pill = page.getByTitle('Show the live preview');
    if (await pv.isVisible()) { await pv.locator('header').click(); await page.keyboard.press('Escape'); }
    await expect(pill).toContainText(/Sampling \d+\/\d+/, { timeout: 15_000 });
  } finally {
    await request.post('/api/queue/cancel', { data: { ids: [...r.prompt_ids, ...await all()] } });
    await request.post('/api/test/engine?paused=false&seconds=0.2');
    await request.put('/api/queue/paused', { data: { paused: false } });
  }
});

test('a new task queues its jobs, cancelling one asks first', async ({ page, request }) => {
  await cards(page).first().click({ button: 'right' });
  await menu(page).getByText('New task...').click();
  const dialog = page.getByRole('dialog');
  await expect(dialog.getByText(/new job/)).toBeVisible();
  await dialog.getByRole('button', { name: 'Queue 10 jobs' }).click();
  await expect(page.getByText('10 jobs queued')).toBeVisible();
  await dialog.getByRole('button', { name: 'Close' }).click();
  await expect(dialog).toBeHidden();
  await page.getByRole('tab', { name: /Queue/ }).click();
  const rows = page.locator('[data-job]');
  await expect(rows.first()).toBeVisible();
  await page.getByRole('button', { name: 'Pause' }).click();
  await expect(page.getByRole('button', { name: 'Resume' })).toBeVisible();
  await page.getByRole('button', { name: 'Resume' }).click();
  await expect(page.getByRole('button', { name: 'Pause' })).toBeVisible();
  await rows.nth(1).click({ button: 'right' });  // a job's collection: set on its prompt, shown in the queue
  await menu(page).getByText('Attributes...').click();
  const win = page.getByRole('dialog', { name: 'Attributes' });
  await expect(win.getByText('1 job')).toBeVisible();
  await expect(win.getByText('The prompt').first()).toBeVisible();  // a job's image has its prompt's values: no override is offered
  await expect(win.getByRole('button', { name: 'Override' })).toHaveCount(0);
  await expect(win.getByRole('button', { name: 'Override' })).toHaveCount(0);  // never from the queue
  await win.getByLabel('Collection').fill('outdoors/by-job');
  await win.getByRole('button', { name: 'Save' }).click();
  await expect(win).toBeHidden();
  await expect(rows.nth(1).getByText('by-job')).toBeVisible();
  await rows.nth(1).click({ button: 'right' });
  await menu(page).getByText('Attributes...').click();
  await expect(win.getByLabel('Collection')).toHaveValue('outdoors/by-job');  // read back: the prompt's
  await win.getByLabel('Collection').fill('');
  await win.getByRole('button', { name: 'Save' }).click();
  await expect(rows.nth(1).getByText('by-job')).toHaveCount(0);
  const n = await rows.count();
  await rows.first().click({ button: 'right' });
  await menu(page).getByText(/Cancel/).click();
  await expect(page.getByRole('dialog').getByText(/Cancel 1 job\?/)).toBeVisible();
  await page.getByRole('dialog').getByRole('button', { name: 'Cancel 1 job' }).click();
  await expect(rows).toHaveCount(n - 1);
  const q = await (await request.get('/api/queue/ids')).json();
  await request.post('/api/queue/cancel', { data: { ids: q.ids } });  // empty again
});

test('a new task: LoRAs added and removed freely, each with a strength for the model and for the text encoder', async ({ page, request }) => {
  await cards(page).first().click();
  await page.keyboard.press(' ');  // Space on the selected card
  const win = page.getByRole('dialog', { name: 'New task' });
  await expect(win.getByRole('combobox', { name: 'LoRA' })).toHaveValue('dmd2_sdxl_4step_lora_fp16');  // the image's own
  await expect(win.getByRole('button', { name: 'DMD2' })).toHaveCount(0);  // offered only while it is not in the list
  await win.getByRole('button', { name: 'Remove' }).click();
  await expect(win.getByRole('combobox', { name: 'LoRA' })).toHaveCount(0);
  await win.getByRole('button', { name: 'DMD2' }).click();  // back at a click
  await win.getByRole('textbox', { name: 'Model strength' }).fill('0.8');
  await win.getByRole('button', { name: 'Add LoRA' }).click();
  await win.getByRole('combobox', { name: 'LoRA' }).nth(1).click();
  await page.getByRole('option', { name: 'detail_tweaker', exact: true }).click();
  await win.getByRole('textbox', { name: 'CLIP strength' }).nth(1).fill('0.5');
  await win.getByRole('button', { name: 'Queue 1 job' }).click();
  await expect(page.getByText('1 job queued')).toBeVisible();
  const q = await (await request.get('/api/queue')).json();
  expect(JSON.stringify(q)).toMatch(/dmd2.*detail_tweaker/);  // both, in the list's order
  await request.post('/api/queue/cancel', { data: { ids: (await (await request.get('/api/queue/ids')).json()).ids } });
});

test('a new task for many images: what they share or Varies; a change goes to all, as if each were opened alone', async ({ page, request }) => {
  await request.put('/api/queue/paused', { data: { paused: true } });  // the jobs wait, to be looked at
  try {
    await cards(page).first().click({ button: 'right' });
    await menu(page).getByText('Select all').click();
    await cards(page).first().click({ button: 'right' });
    await menu(page).getByText(/^New task for \d+ images\.\.\.$/).click();
    const dialog = page.getByRole('dialog', { name: 'New task' });
    await expect(dialog.getByText(/^\d+ images$/)).toBeVisible();
    const field = dialog.getByRole('textbox', { name: /^Prompt( G)?$/ }).first();
    await expect(field).toHaveAttribute('placeholder', 'Varies');  // two prompts among them
    await field.fill('a red fox in the snow');  // one prompt for all, in place of each one's own: nothing to add around it
    await expect(dialog.getByRole('button', { name: 'Append...' })).toHaveCount(0);
    await field.fill('');  // each one's own again
    await expect(field).toHaveAttribute('placeholder', 'Varies');
    await dialog.getByRole('button', { name: 'Append...' }).first().click();
    const add = page.getByRole('dialog', { name: /^Append to prompt( g)?$/ });
    await add.getByLabel('Text').fill('golden hour');
    await add.getByRole('button', { name: 'Append' }).click();
    await expect(dialog.getByText('golden hour')).toBeVisible();
    await dialog.getByLabel('Steps').fill('12');
    await expect(dialog.getByRole('radio', { name: /This same seed/ })).toBeChecked();  // changed: each one's own seed
    const ids = (await (await request.get('/api/images/ids', { params: { meta: 'with' } })).json()).ids;
    const want = await (await request.post('/api/gen/plan', { data: { image_ids: ids, seed_mode: 'same', settings: { steps: 12 },
      prompt_add: { positive: { after: 'golden hour' } } } })).json();
    expect(want.send).toBeGreaterThan(1);
    const go = dialog.getByRole('button', { name: `Queue ${want.send} jobs` });
    await expect(go).toBeVisible();
    await go.click();
    await expect(page.getByText(`${ids.length} images accepted.`)).toBeVisible();
    const q = await (await request.get('/api/queue', { params: { limit: 500 } })).json();
    const mine = q.pending.slice(-want.send);
    expect(mine.every((j: { steps: number; positive: string }) => j.steps === 12 && j.positive.includes('golden hour'))).toBe(true);
    expect(new Set(mine.map((j: { positive: string }) => j.positive)).size).toBeGreaterThan(1);  // each kept its own prompt
    await request.post('/api/queue/cancel', { data: { ids: mine.map((j: { id: string }) => j.id) } });
  } finally {
    await request.put('/api/queue/paused', { data: { paused: false } });
  }
});

test('the server gone mid-session (an update): the page stays as it is and says so, with no error for each request that failed', async ({ browser }) => {
  const ctx = await browser.newContext({ serviceWorkers: 'block', viewport: { width: 1440, height: 900 } });  // every request the page makes, seen by the test
  const page = await ctx.newPage();
  await page.goto('/');
  await expect(cards(page).first()).toBeVisible();
  const shown = await cards(page).count();
  await page.route('**/api/**', r => r.fulfill({ status: 502, contentType: 'text/html', body: '<html><body>502 Bad Gateway</body></html>' }));  // the web proxy's own answer
  await page.getByRole('tab', { name: 'Queue' }).click();  // anything that asks the server
  await expect(page.getByRole('status').filter({ hasText: 'ComfyShelf is not reachable' })).toBeVisible();
  await expect(page.getByText('Connecting to ComfyShelf')).toHaveCount(0);  // the page is not taken away
  await expect(page.getByText(/^502/)).toHaveCount(0);
  await page.getByRole('tab', { name: 'Gallery' }).click();  // what was loaded is still there, and the tabs still work
  await expect(cards(page).first()).toBeVisible();
  expect(await cards(page).count()).toBe(shown);
  await page.unroute('**/api/**');  // back
  await expect(page.getByRole('status').filter({ hasText: 'ComfyShelf is not reachable' })).toHaveCount(0, { timeout: 15_000 });
  await expect(cards(page).first()).toBeVisible();
  await ctx.close();
});

test('the server away for a few seconds (an update): a list being loaded arrives a little late, with no error', async ({ browser }) => {
  const ctx = await browser.newContext({ serviceWorkers: 'block', viewport: { width: 1440, height: 900 } });
  const page = await ctx.newPage();
  await page.goto('/');
  await expect(cards(page).first()).toBeVisible();
  const back = Date.now() + 3000;
  let refused = 0;
  await page.route('**/api/**', r => {  // the web proxy's own answer, for three seconds
    if (Date.now() >= back) return r.continue();
    refused++;
    return r.fulfill({ status: 502, contentType: 'text/html', body: '<html><body>502 Bad Gateway</body></html>' });
  });
  await openMenu(page, 'Tools');  // a view not loaded yet: what it reads is asked for while the server is away
  await expect(page.getByRole('status').filter({ hasText: 'ComfyShelf is not reachable' })).toBeVisible();
  await expect(page.getByRole('status').filter({ hasText: 'ComfyShelf is not reachable' })).toHaveCount(0, { timeout: 15_000 });
  expect(refused).toBeGreaterThan(0);
  await expect(page.getByText(/not answering|^502/)).toHaveCount(0);  // nothing failed: it was asked again
  await page.getByRole('tab', { name: 'Gallery' }).click();
  await expect(cards(page).first()).toBeVisible();
  await ctx.close();
});

test('two images compared: side by side, slider, difference; the other picked from the same prompt', async ({ page }) => {
  await cards(page).nth(0).click({ modifiers: ['Control'] });
  await cards(page).nth(1).click({ modifiers: ['Control'] });
  await page.getByRole('toolbar', { name: 'Selection' }).getByRole('button', { name: 'Compare' }).click();
  const win = page.getByRole('dialog', { name: 'Compare' });
  await expect(win.getByRole('img', { name: 'A', exact: true })).toBeVisible();
  await expect(win.getByRole('img', { name: 'B', exact: true })).toBeVisible();
  await expect(win.getByText(/^[\w ]+: .+ → .+$/).first()).toBeVisible();  // what differs
  const stage = win.getByRole('img', { name: 'A', exact: true });
  await stage.hover();
  await page.mouse.wheel(0, -400);  // zoom one: both zoom
  const scale = (name: string) => win.getByRole('img', { name, exact: true }).evaluate(el => getComputedStyle(el.parentElement!).transform);
  expect(await scale('A')).not.toBe('none');
  expect(await scale('A')).toBe(await scale('B'));
  await win.getByText('Slider').click();
  const handle = win.getByRole('slider', { name: 'A and B' });
  await handle.focus();
  await page.keyboard.press('ArrowLeft');
  await expect(handle).toHaveAttribute('aria-valuenow', '45');
  await win.getByText('Difference').click();
  await expect(win.getByRole('img', { name: 'A − B' })).toBeVisible();
  await win.getByRole('button', { name: 'Another B...' }).click();
  await expect(win.getByText('Compare with...')).toBeVisible();
  await win.locator('img[src*="/thumb/"]').first().click();  // the same prompt's
  await expect(win.getByRole('img', { name: 'A − B' })).toBeVisible();
  await page.keyboard.press('Escape');
  await cards(page).nth(2).click({ button: 'right' });  // from one image: pick the other first
  await menu(page).getByText('Compare with...').click();
  await expect(win.getByText('Compare with...')).toBeVisible();
  await page.keyboard.press('Escape');
});

test('collection and tags: set on a prompt, filtered by collection and by tags (all or any)', async ({ page, request }) => {
  await cards(page).first().click({ button: 'right' });
  await menu(page).getByText('Attributes...').click();  // one window, a field for each attribute
  const win = page.getByRole('dialog', { name: 'Attributes' });
  await win.getByLabel('Collection').fill('outdoors/park');
  for (const t of ['sunny', 'family']) { await win.getByLabel('Tags').pressSequentially(t); await page.keyboard.press('Enter'); }
  await win.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByText('Saved')).toBeVisible();
  await expect(win).toHaveCount(0);
  const side = page.getByRole('complementary').first();
  await side.getByLabel('Search collection').fill('park');
  await side.getByRole('option', { name: /^outdoors\/park/ }).click();
  await expect(page.getByRole('button', { name: 'Not outdoors/park' })).toBeAttached();
  await expect(page.getByText('28 images')).toHaveCount(0);  // the filtered list is in, not the one before it
  const inPark = await cards(page).count();
  expect(inPark).toBeGreaterThan(1);
  await page.getByRole('button', { name: 'Not outdoors/park' }).click({ force: true });
  await side.getByLabel('Search tags').click();
  await side.getByRole('option', { name: /^sunny/ }).click();
  await side.getByLabel('Search tags').click();
  await side.getByRole('option', { name: /^family/ }).click({ modifiers: ['Control'] });
  await expect(cards(page)).toHaveCount(inPark);
  await page.getByRole('radiogroup', { name: 'Tags' }).getByText('All').click();
  await expect(cards(page)).toHaveCount(inPark);
  await page.getByRole('button', { name: 'Not sunny' }).click({ force: true });
  await page.getByRole('button', { name: 'Not family' }).click({ force: true });
  // put it back as it was
  const it = (await (await request.get('/api/images', { params: { limit: 1000 } })).json()).items.find((x: { collection: string }) => x.collection === 'outdoors/park');
  await request.put('/api/attributes/collection/values', { data: { prompts: [it.prompt_hash], value: null } });
  await request.put('/api/attributes/tags/values', { data: { prompts: [it.prompt_hash], value: [] } });
});

test('an override: only from an image, marked as one, and removed with "Use the prompt\'s"', async ({ page }) => {
  await cards(page).first().click({ button: 'right' });
  await menu(page).getByText('Attributes...').click();
  const win = page.getByRole('dialog', { name: 'Attributes' });
  await expect(win.getByText('The prompt').first()).toBeVisible();  // a collection is the prompt's, unless overridden
  await win.getByRole('button', { name: 'Override' }).first().click();
  await expect(win.getByText('This image only')).toBeVisible();
  await win.getByLabel('Collection').fill('solo/one');
  await win.getByRole('button', { name: 'Save' }).click();
  await expect(win).toHaveCount(0);
  // the side panel: its groups in order, the override marked with what the prompt has, and the picture's own controls
  await details(cards(page).first());
  const panel = page.getByRole('complementary', { name: 'Details' });
  await expect(panel.locator('h4 button')).toHaveText([/Attributes/, /Model/, /Sampling/, /Prompt/, /Similar/, /File/]);
  await panel.getByRole('button', { name: 'Override' }).hover();
  await expect(page.getByRole('tooltip')).toHaveText(/^Overrides prompt: (?!solo\/one).+/);
  await expect(panel.getByRole('button', { name: 'New task...' })).toBeVisible();
  await expect(panel.getByRole('link', { name: 'Open in a new tab' })).toHaveAttribute('target', '_blank');
  await panel.getByRole('button', { name: 'Full screen' }).click();
  await expect(panel).toHaveAttribute('data-full', 'true');  // the picture over the whole screen, with its own buttons
  await expect(panel.getByRole('button', { name: 'Zoom in' })).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(panel).not.toHaveAttribute('data-full');
  await expect(panel).toBeVisible();  // the panel stays
  await page.keyboard.press('Escape');
  await cards(page).first().click({ button: 'right' });
  await menu(page).getByText('Attributes...').click();
  await expect(win.getByLabel('Collection')).toHaveValue('solo/one');
  await expect(win.locator('[data-tone="warn"]', { hasText: 'Override' })).toBeVisible();
  await win.getByRole('button', { name: 'Use prompt value' }).click();
  await expect(win.getByText('The prompt').first()).toBeVisible();
  await win.getByRole('button', { name: 'Save' }).click();
  await expect(win).toHaveCount(0);
  await cards(page).first().click({ button: 'right' });
  await menu(page).getByText('Attributes...').click();
  await expect(win.locator('[data-tone="warn"]', { hasText: 'Override' })).toHaveCount(0);
  await expect(win.getByLabel('Collection')).not.toHaveValue('solo/one');
  await win.getByRole('button', { name: 'Cancel' }).click();
});

test('an image being made: in the gallery, marked; stars given in the side panel, which then shows the image itself with them', async ({ page, request }) => {
  test.setTimeout(75_000);  // the job takes 20 seconds: long enough to act on it while it runs
  const all = async () => { const q = await (await request.get('/api/queue')).json(); return [...q.running.map((j: { id: string }) => j.id), ...(await (await request.get('/api/queue/ids')).json()).ids]; };
  // only this test's job runs: what earlier tests left is cancelled, and the engine let go until it has ended
  await request.post('/api/queue/cancel', { data: { ids: await all() } });
  await request.put('/api/queue/paused', { data: { paused: false } });
  await request.post('/api/test/engine?paused=false&seconds=0.2');
  await expect.poll(async () => (await all()).length, { timeout: 20_000 }).toBe(0);
  await request.post('/api/test/unmake');
  const total = async () => (await (await request.get('/api/images?limit=1')).json()).total as number, before = await total();
  const it = (await (await request.get('/api/images', { params: { limit: 1 } })).json()).items[0];
  await request.post('/api/test/engine?paused=false&seconds=20');
  await request.post('/api/gen/submit', { data: { image_id: it.id, seed_mode: 'list', seed_spec: '777001' } });
  try {
    const live = page.getByLabel('Live preview');
    await expect(live).toBeVisible({ timeout: 15_000 });
    await expect.poll(async () => (await (await request.get('/api/comfy/status')).json()).running_id, { timeout: 15_000 }).toBeTruthy();
    const making = page.locator('[data-making]');  // in the gallery too, where it will be (the newest first), marked
    await expect(making).toHaveCount(1, { timeout: 15_000 });
    await expect(making.getByText('In progress')).toBeVisible();
    await expect(cards(page).first()).toHaveAttribute('data-making', /./);
    await details(making);  // the side panel shows the image being made
    const panel = page.getByRole('complementary', { name: 'Details' });
    await expect(panel.getByText('Generating')).toBeVisible();
    await page.keyboard.press('ArrowRight');  // a card like the others: the arrows go on from it, and back to it
    await expect(panel.getByRole('link', { name: 'Open in a new tab' })).toBeVisible();
    await page.keyboard.press('ArrowLeft');
    await expect(panel.getByText('Generating')).toBeVisible();
    // one picture of it, the same everywhere it is shown: its card, the side panel (reached with the arrows too), the live preview
    await expect(making.locator('img')).toHaveAttribute('src', /^blob:/, { timeout: 15_000 });
    await expect(panel.locator('img[data-main]')).toHaveAttribute('src', /^blob:/);
    await expect(live.locator('img').first()).toHaveAttribute('src', /^blob:/);
    await page.keyboard.press('ArrowRight');
    await page.keyboard.press('ArrowLeft');
    await expect(panel.locator('img[data-main]')).toHaveAttribute('src', /^blob:/);
    const task = page.getByRole('dialog', { name: 'New task' });
    const opens = async (how: () => Promise<unknown>, what: RegExp) => {  // New task from it: its job's, alone or with others
      await how();
      await expect(task.getByRole('button', { name: what })).toBeVisible();
      await expect(task.getByText('No image with a ComfyUI workflow')).toHaveCount(0);
      await page.keyboard.press('Escape');
      await expect(task).toHaveCount(0);
    };
    await opens(() => panel.getByRole('button', { name: 'New task...' }).click(), /^Queue(?! at the top)/);
    await page.keyboard.press('Escape');  // the side panel (it lies over the cards)
    await pick(cards(page).nth(1));
    await cards(page).nth(2).click({ modifiers: ['Control'] });  // two selected
    await making.dblclick();  // a double click: its side panel, and the selection as it was
    await expect(panel.getByText('Generating')).toBeVisible();
    await expect(page.locator('[data-picked]')).toHaveCount(2);
    await expect(making).not.toHaveAttribute('data-picked', /./);
    await page.keyboard.press('Escape');
    await expect(panel).toHaveCount(0);
    await page.keyboard.press('Escape');  // nothing else to close: the selection is cleared
    await expect(page.locator('[data-picked]')).toHaveCount(0);
    await cards(page).nth(1).click({ modifiers: ['Control'] });
    await cards(page).nth(2).click({ modifiers: ['Control'] });
    await making.click({ modifiers: ['Control'] });  // two images and the one being made, as a batch
    await opens(async () => { await page.keyboard.press(' '); await expect(task.getByText('3 images')).toBeVisible(); }, /Queue 30 jobs/);  // 10 random seeds each
    await details(making);
    await panel.getByRole('group', { name: 'Stars' }).getByTitle(/\(3\)/).click();
    await expect(panel.getByRole('link', { name: 'Open in a new tab' })).toBeVisible({ timeout: 30_000 });  // done: the image itself
    await expect(panel.getByText('Generating')).toHaveCount(0);
    await expect(panel.getByRole('group', { name: 'Stars' }).locator('[data-on]')).toHaveCount(3);
    await expect(making).toHaveCount(0);  // in the gallery: the image itself, in the same place
    await expect(cards(page).first().getByText('★★★', { exact: true })).toBeVisible();
  } finally {
    await request.post('/api/test/engine?paused=true');
    await request.post('/api/queue/cancel', { data: { ids: await all() } });
    await expect.poll(async () => { await request.post('/api/test/unmake'); return total(); }, { timeout: 15_000 }).toBe(before);
  }
});

test('a stack: every image seen, those with the same values side by side, and reached with the arrows', async ({ page }) => {
  test.setTimeout(75_000);  // many steps, some of them waits of two seconds: 25 seconds on a quiet machine
  await page.addLocatorHandler(page.getByLabel('Live preview'), () => page.getByRole('button', { name: 'Minimise preview' }).click());  // a job left running
  await page.getByRole('button', { name: 'Stack by' }).click();  // Stack by CFG
  await page.getByRole('menuitemcheckbox', { name: 'CFG' }).click();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('menuitemcheckbox', { name: 'CFG' })).toBeHidden();
  await page.mouse.move(2, 2);
  const stacks = page.locator('button[title*=" variations: "]'), panel = page.locator('[data-stack-panel]');
  await expect(stacks.first()).toBeVisible();
  let crowdedStack = -1;
  for (let s = 0; s < await stacks.count(); s++) {  // each one's preview: no card over another
    const card = stacks.nth(s).locator('..').locator('[data-i]').first();
    await card.scrollIntoViewIfNeeded();
    const b = await settledBox(card);  // the scroll over: the pointer lands on this card
    await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2);
    await expect(panel).toBeVisible({ timeout: 4000 });
    const boxes = await panel.locator('[data-i]').evaluateAll(els => els.map(e => e.getBoundingClientRect()).map(r => [r.left, r.top, r.right, r.bottom]));
    for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
      const [a, c] = [boxes[i], boxes[j]];
      expect(a[2] <= c[0] + 1 || c[2] <= a[0] + 1 || a[3] <= c[1] + 1 || c[3] <= a[1] + 1).toBe(true);
    }
    if (await panel.locator('[class*="cell"]').evaluateAll(cs => cs.some(x => x.querySelectorAll('[data-i]').length > 1))) crowdedStack = s;
    await page.mouse.move(2, 2);
    await expect(panel).toHaveCount(0);
  }
  expect(crowdedStack).toBeGreaterThanOrEqual(0);  // the demo has one: two images made the same way
  const pile = stacks.nth(crowdedStack).locator('..').locator('[data-i]').first();
  await pile.scrollIntoViewIfNeeded();
  await stacks.nth(crowdedStack).click();  // its count pins it (a click on the stack itself selects it): the arrows go from one to the other
  await expect(panel).toHaveAttribute('data-pinned', /./);
  const at = await panel.locator('[class*="cell"]').evaluateAll(cs => cs.findIndex(x => x.querySelectorAll('[data-i]').length > 1));
  const two = panel.locator('[class*="cell"]').nth(at).locator('[data-i]');
  await two.nth(0).click();
  await expect(two.nth(0)).toHaveAttribute('data-current');
  await expect(page.getByRole('button', { name: 'New task...' })).toBeVisible();  // its details open
  await page.keyboard.press('ArrowRight');
  await expect(two.nth(1)).toHaveAttribute('data-current');
  await expect(two.nth(0)).not.toHaveAttribute('data-current');
});

test('variations stack into one card: stacked by CFG, a preview on a hold, pinned by a click (the gallery for a while), one layer at a time', async ({ page }) => {
  await page.getByRole('button', { name: 'Stack by' }).click();  // Stack by
  await page.getByRole('menuitemcheckbox', { name: 'CFG' }).click();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('menuitemcheckbox', { name: 'CFG' })).toBeHidden();  // the picker closed (clicking on while it fades reopens it)
  await page.mouse.move(2, 2);
  const stacks = page.locator('button[title*=" variations: "]');
  await expect(stacks.first()).toBeVisible();
  const n = Number(await stacks.first().textContent());  // CFG values of one seed, model and prompt
  expect(n).toBeGreaterThan(1);
  const panel = page.locator('[data-stack-panel]');
  const top = stacks.first().locator('..').locator('[data-i]').first(), b = (await top.boundingBox())!;
  await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2);  // held: a preview, after a moment
  await expect(panel).toBeHidden();
  await expect(panel).toBeVisible({ timeout: 4000 });
  await expect(panel.getByText(/^CFG$/)).toBeVisible();  // the axis named
  await expect(panel.locator('[data-i]')).toHaveCount(n);
  await page.mouse.move(2, 2);  // gone: folded
  await expect(panel).toHaveCount(0);
  await stacks.first().click();  // its count: pinned, no details
  await expect(panel).toHaveAttribute('data-pinned', /./);
  await expect(page.getByRole('button', { name: 'New task...' })).toHaveCount(0);
  await page.mouse.move(2, 2);
  await expect(panel).toBeVisible();  // stays
  const tops = panel.locator('[class*="cell"] > :last-child [data-i]');  // the last card in each cell
  await pick(tops.first());  // the panel is the gallery: a card picked, a range, all
  await expect(panel.locator('[data-picked]')).toHaveCount(1);
  await pick(tops.last(), { modifiers: ['Shift'] });
  expect(await panel.locator('[data-picked]').count()).toBeGreaterThanOrEqual(2);
  await page.keyboard.press('Control+a');
  await expect(panel.locator('[data-picked]')).toHaveCount(n);
  await page.keyboard.press('Escape');  // the stack
  await expect(panel).toHaveCount(0);
  await page.getByRole('button', { name: 'Layer above' }).click();  // the first layer: one card per stack, in place
  await expect(page.getByText(/^1\/\d$/)).toBeVisible();
  await expect(stacks).toHaveCount(0);  // one card per stack, no counts
  await page.getByRole('button', { name: 'Layer above' }).click();
  await expect(page.getByText(/^2\/\d$/)).toBeVisible();
  await page.getByRole('button', { name: /^Layer .*: show all$/ }).click();
  await expect(stacks.first()).toBeVisible();
});

test('a pinned stack takes in its images generated since, and the one being made', async ({ page, request }) => {
  test.setTimeout(60_000);
  const all = async () => { const q = await (await request.get('/api/queue')).json(); return [...q.running.map((j: { id: string }) => j.id), ...(await (await request.get('/api/queue/ids')).json()).ids]; };
  await request.post('/api/queue/cancel', { data: { ids: await all() } });
  await request.put('/api/queue/paused', { data: { paused: false } });
  await request.post('/api/test/engine?paused=false&seconds=0.2');
  await expect.poll(async () => (await all()).length, { timeout: 20_000 }).toBe(0);
  await request.post('/api/test/unmake');
  const total = async () => (await (await request.get('/api/images?limit=1')).json()).total as number, before = await total();
  await page.getByRole('button', { name: 'Stack by' }).click();  // Stack by
  await page.getByRole('menuitemcheckbox', { name: 'CFG' }).click();
  await page.getByRole('menuitemcheckbox', { name: /^dim/i }).click();  // the stand-in engine's images are smaller than the latent
  await page.keyboard.press('Escape');
  await expect(page.getByRole('menuitemcheckbox', { name: 'CFG' })).toBeHidden();
  await page.mouse.move(2, 2);
  const stacks = page.locator('button[title*=" variations: "]'), panel = page.locator('[data-stack-panel]');
  await expect(stacks.first()).toBeVisible();
  await stacks.first().click();  // the newest image's stack
  await expect(panel).toHaveAttribute('data-pinned', /./);
  const n = await panel.locator('[data-i]').count();
  const thumb = await panel.locator('[data-i] img').first().getAttribute('src');  // one of its images, to generate again
  const listed = (await (await request.get('/api/images', { params: { limit: 200, meta: 'with' } })).json()).items as { id: number; seed: number; cfg: number; thumb: string }[];
  const it = listed.find(x => x.thumb === thumb)!;
  try {
    await request.post('/api/test/engine?paused=false&seconds=4');
    const sent = await (await request.post('/api/gen/submit', {  // the same picture at another CFG: a new layer of this stack
      data: { image_id: it.id, seed_mode: 'list', seed_spec: String(it.seed), settings: { cfg: it.cfg + 0.5 } } })).json();
    expect(sent.sent).toBe(1);
    await expect(panel.locator('[data-making]')).toHaveCount(1, { timeout: 15_000 });  // being made: in the stack already
    await expect(panel.locator('[data-i]')).toHaveCount(n + 1);
    await expect(panel.locator('[data-making]')).toHaveCount(0, { timeout: 20_000 });  // done: the image itself, still there
    await expect(panel.locator('[data-i]')).toHaveCount(n + 1);
    await expect(panel).toHaveAttribute('data-pinned', /./);
  } finally {
    await page.keyboard.press('Escape');
    await request.post('/api/test/engine?paused=true');
    await request.post('/api/queue/cancel', { data: { ids: await all() } });
    await expect.poll(async () => { await request.post('/api/test/unmake'); return total(); }, { timeout: 15_000 }).toBe(before);
  }
});

test('in the Matrix, a field put on the grid (X or Y) leaves Stack by', async ({ page }) => {
  await page.locator('label', { hasText: /^Matrix$/ }).click();
  await page.getByRole('button', { name: 'Stack by' }).click();
  await page.getByRole('menuitemcheckbox', { name: 'CFG' }).click();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('menuitemcheckbox', { name: 'CFG' })).toBeHidden();
  await expect(page.getByRole('button', { name: 'Stack by' })).toContainText('CFG');
  await page.getByRole('button', { name: 'seed ▾' }).click();  // across (Y)
  await page.getByRole('menuitemcheckbox', { name: 'CFG' }).click();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('button', { name: 'seed + CFG ▾' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Stack by' })).toContainText('none');  // Stack by, empty again
});

test('the gallery sorts by any attribute that sorts, either way, with the direction its own button', async ({ page, request }) => {
  const ids = async () => cards(page).evaluateAll(cs => cs.map(c => (c as HTMLElement).getAttribute('aria-label')));
  const api = async (p: Record<string, string>) => (await (await request.get('/api/images', { params: { limit: 200, ...p } })).json()).items as { seed: number }[];
  const sortBy = page.getByRole('button', { name: 'Sort by' });
  await expect(sortBy).toHaveText('Generated');
  const direction = page.getByRole('button', { name: /^Sort direction/ });
  await expect(direction).toHaveAccessibleName('Sort direction: Descending');
  const newest = await ids();
  await direction.click();
  await expect(direction).toHaveAccessibleName('Sort direction: Ascending');
  await expect.poll(ids).toEqual([...newest].reverse());   // the oldest first: the same images the other way round
  await sortBy.click();
  // a short list: the main ones, then Sampling's under its own heading; nothing that is only for filtering
  await expect(menu(page).locator('[role^=menuitem]')).toHaveText([/Generated/, /Dimensions/, /Name/, /Collection/, /Prompt/, /Model/, /LoRA/, /Sampling/]);
  await menu(page).getByText('Sampling', { exact: true }).click();
  await expect(page.getByText('Denoise', { exact: true })).toBeVisible();
  await page.locator('[role^=menuitem]', { hasText: /^Seed$/ }).click();
  await expect(sortBy).toHaveText('Seed');
  const rising = (await api({ sort: 'seed', desc: 'false', meta: 'with' })).map(i => i.seed);
  expect(rising).toEqual([...rising].sort((a, b) => a - b));
  await expect(cards(page).first()).toContainText(`Z=${rising[0]}`);
  await direction.click();
  await expect(cards(page).first()).toContainText(`Z=${rising[rising.length - 1]}`);
  await sortBy.click();
  await menu(page).getByText('Generated', { exact: true }).click();   // back as it was, for the tests after this one
  await expect.poll(ids).toEqual(newest);
});

test('grouped, the rows follow the sort: each row placed by its edge image, a page whole rows', async ({ page, request }) => {
  await page.emulateMedia({ reducedMotion: 'no-preference' });  // the rows slide to their places
  type Item = { id: number; prompt_hash: string; row: number };
  const ask = async (desc: boolean) => (await (await request.get('/api/images', { params: { rows: 'prompt', sort: 'made', desc: String(desc), meta: 'with', min_rows: '1000', min_images: '1' } })).json()).items as Item[];
  const firstRow = async (desc: boolean) => (await ask(desc))[0].prompt_hash.slice(0, 8);
  const plain = (await (await request.get('/api/images', { params: { sort: 'made', desc: 'false', meta: 'with', limit: '1' } })).json()).items[0].prompt_hash.slice(0, 8);
  expect(await firstRow(false)).toBe(plain);   // ascending: the row with the oldest image first
  await page.getByLabel('Group by').first().click();
  await page.getByRole('option', { name: 'prompt', exact: true }).click();
  const heads = page.locator('[data-group]');
  await expect(heads.first()).toContainText(await firstRow(true));   // descending: the row with the newest image first
  await page.evaluate(() => {  // the rows' animations counted as they start (they may be over before they are looked at)
    const w = window as unknown as { flips: number }, animate = Element.prototype.animate;
    w.flips = 0;
    Element.prototype.animate = function (this: Element, ...a: Parameters<Element['animate']>) {
      if (this.matches('[data-flip]')) w.flips++;
      return animate.apply(this, a);
    };
  });
  const order = () => page.evaluate(() => [...document.querySelectorAll<HTMLElement>('[data-flip]')].map(e => e.dataset.flip!.slice(0, 8)));
  const before = await order();
  // one row can hold both the oldest and the newest image (the tests before this one add images): then it is first
  // either way, and turning the order round moves nothing
  const moves = await firstRow(true) !== plain;
  await page.getByRole('button', { name: /^Sort direction/ }).click();
  await expect(heads.first()).toContainText(plain);
  const flips = () => page.evaluate(() => (window as unknown as { flips: number }).flips);
  if (moves) {  // the rows that changed places slide there, and the one that rose most glows: seen as it happens
    const why = JSON.stringify({ before, after: await order(), still: await page.evaluate(() => matchMedia('(prefers-reduced-motion: reduce)').matches) });
    await expect.poll(flips, { message: why }).toBeGreaterThan(0);
  } else {  // nothing changed places: nothing slides
    await page.waitForTimeout(300);
    expect(await flips()).toBe(0);
  }
  const ids = (await ask(false)).map(i => i.id);   // every card, row after row, in the server's order
  await expect.poll(() => cards(page).evaluateAll(cs => cs.length)).toBe(ids.length);
  await page.getByRole('button', { name: /^Sort direction/ }).click();   // back as it was, for the tests after this one
  await page.getByLabel('Group by').first().click();
  await page.getByRole('option', { name: 'none', exact: true }).click();
});

test('Ctrl+F goes to the open tab\'s own search; Tools has one that narrows the open tool', async ({ page }) => {
  await page.keyboard.press('Control+f');
  await expect(page.getByPlaceholder('Search name, prompt, path or #hash')).toBeFocused();
  await page.getByRole('tab', { name: /^Queue/ }).click();
  await expect(page.getByPlaceholder('Filter: text, seed or #hash')).toBeVisible();  // the tab is there before the key is pressed
  await page.locator('body').click({ position: { x: 5, y: 300 } });
  await page.keyboard.press('Control+f');
  await expect(page.getByPlaceholder('Filter: text, seed or #hash')).toBeFocused();
  // how many rows match is always beside the filter, with one page or none too (its arrows then have nowhere to go)
  await expect(page.locator('[data-count]')).toHaveText(/^(0 of 0|1–\d+ of \d+)$/);
  await expect(page.getByRole('button', { name: 'Previous page' }).first()).toBeDisabled();
  await page.keyboard.type('zq 20 cats');   // a word too short for the prompts: the Queue names it (a short number is for the numbers)
  await expect(page.locator('[data-short]')).toHaveText(/Prompts not searched: zq$/);
  await expect(page.locator('[data-count]')).toHaveText('0 of 0');  // nothing matches: said, not left blank
  await page.getByPlaceholder('Filter: text, seed or #hash').fill('');
  await expect(page.locator('[data-short]')).toHaveCount(0);
  await openMenu(page, 'Library');
  await page.getByRole('button', { name: 'Models' }).click();
  await page.keyboard.press('Control+f');
  const search = page.getByLabel('Search library');
  await expect(search).toBeFocused();
  await expect(search).toHaveAttribute('placeholder', 'Search models');
  await search.fill('juggernaut');
  await expect(page.getByRole('cell', { name: /juggernaut/i }).first()).toBeVisible();
  await expect(page.getByRole('cell', { name: /cyberrealistic/i })).toHaveCount(0);
  await search.fill('nothing like this');
  await expect(page.getByText('No model here matches the search.')).toBeVisible();
  await page.getByRole('button', { name: 'Import' }).click();  // a tool without a list: nothing to search
  await expect(search).toBeDisabled();
  await page.getByRole('button', { name: 'Models' }).click();
  await search.fill('');
});

test('Dimensions and LoRA strength as gallery filters, and what a card shows: each a choice in Settings', async ({ page }) => {
  const total = await cards(page).count();
  const cap = cards(page).first();
  await expect(cap).toContainText('S=');
  await openMenu(page, 'Settings');
  const settings = page.getByRole('dialog', { name: 'Settings' });
  await settings.getByRole('tab', { name: 'Attributes', exact: true }).click();
  const tick = async (label: string, on: boolean) => {  // the box follows the click a moment later (it is saved, then drawn)
    const box = settings.getByLabel(label);
    if (await box.isChecked() !== on) await box.click();
    await (on ? expect(box).toBeChecked() : expect(box).not.toBeChecked());
  };
  await tick('Dimensions: Gallery filters', true);
  await tick('LoRA strength: Gallery filters', true);
  await tick('Dimensions: Cards', true);
  await tick('Steps: Cards', false);
  await page.keyboard.press('Escape');
  const side = page.getByRole('complementary').first();
  await expect(side.getByRole('heading', { name: 'Dimensions' })).toBeVisible();
  await expect(cap).toContainText('448×576');   // on the card now
  await expect(cap).not.toContainText('S=');     // and steps no longer
  // a strength no image has: nothing; a range that holds them all: everything with a LoRA
  const strength = side.getByLabel('LoRA strength');
  await strength.fill('50-60');
  await expect(cards(page)).toHaveCount(0);
  await strength.fill('0-2');
  await expect.poll(() => cards(page).count()).toBeGreaterThan(0);
  expect(await cards(page).count()).toBeLessThanOrEqual(total);
  await strength.fill('strong');   // not a number: left as it was, marked
  await expect(strength).toHaveAttribute('aria-invalid', 'true');
  await strength.fill('');
  await expect(cards(page)).toHaveCount(total);
  // back as it was, for the tests after this one
  await openMenu(page, 'Settings');
  await settings.getByRole('tab', { name: 'Attributes', exact: true }).click();
  await tick('Dimensions: Gallery filters', false);
  await tick('LoRA strength: Gallery filters', false);
  await tick('Dimensions: Cards', false);
  await tick('Steps: Cards', true);
});

test('an attribute of your own: defined in Settings, given from the image menu, filtered in the sidebar, then deleted', async ({ page }) => {
  test.slow();  // a long walk through Settings, the menu and the sidebar: near the default limit on a busy runner
  await openMenu(page, 'Settings');
  const settings = page.getByRole('dialog', { name: 'Settings' });
  await settings.getByRole('tab', { name: 'Attributes', exact: true }).click();
  await expect(settings.getByText('Generation')).toBeVisible();  // the modules, the one the app needs always on
  await settings.getByLabel("New attribute's name").fill('Style');
  await settings.getByLabel("New attribute's type").click();
  await page.getByRole('option', { name: 'Choice' }).click();
  for (const c of ['anime', 'photo']) { await settings.getByLabel('Choices').pressSequentially(c); await page.keyboard.press('Enter'); }
  await settings.getByRole('button', { name: 'Add attribute' }).click();
  await expect(settings.getByRole('cell', { name: 'Style', exact: true }).first()).toBeVisible();
  await page.keyboard.press('Escape');

  await cards(page).first().click({ button: 'right' });
  await menu(page).getByText('Attributes...').click();
  const win = page.getByRole('dialog', { name: 'Attributes' });
  await win.getByLabel('Style').click();
  await page.getByRole('option', { name: 'photo' }).click();
  await win.getByRole('button', { name: 'Save' }).click();
  await expect(win).toHaveCount(0);
  const side = page.getByRole('complementary').first();
  const chip = side.locator('[data-list="style"] [data-v="photo"]');
  await expect(chip).toContainText('1');
  await chip.click();
  await expect(cards(page)).toHaveCount(1);
  await side.locator('[data-list="style"]').locator('..').getByRole('button', { name: 'clear' }).click();
  await page.getByLabel('Group by').first().click();  // an axis too: the gallery grouped by it
  await page.getByRole('option', { name: 'Style', exact: true }).click();
  await expect(page.getByText(/^Style photo/)).toBeVisible();
  await page.getByLabel('Group by').first().click();
  await page.getByRole('option', { name: 'none', exact: true }).click();

  await openMenu(page, 'Settings');  // switched off for everyone: gone from the menu and the sidebar
  await settings.getByRole('tab', { name: 'Attributes', exact: true }).click();
  await expect(settings.getByLabel('Use Collection')).toBeDisabled();  // the app needs it
  await settings.getByLabel('Use Style').click();  // checked again once the server has it
  await expect(settings.getByLabel('Use Style')).not.toBeChecked();
  await page.keyboard.press('Escape');
  await expect(side.locator('[data-list="style"]')).toHaveCount(0);
  await cards(page).first().click({ button: 'right' });
  await menu(page).getByText('Attributes...').click();
  await expect(win.getByLabel('Tags')).toBeVisible();
  await expect(win.getByLabel('Style')).toHaveCount(0);
  await win.getByRole('button', { name: 'Cancel' }).click();

  await openMenu(page, 'Settings');
  await settings.getByRole('tab', { name: 'Attributes', exact: true }).click();
  await settings.getByLabel('Use Style').click();
  await expect(settings.getByLabel('Use Style')).toBeChecked();
  // where each shows: one order for every list, changed by dragging a row (or with the arrows on its handle)
  await expect(settings.getByLabel('Style: New task, canvas')).toHaveCount(0);  // an image's own: not given before there is an image
  await expect(settings.getByLabel('Tags: New task, canvas')).toBeChecked();
  await expect(settings.locator('tr[data-sort-id="auto"]')).toHaveCount(0);  // placed by the app itself
  const names = () => settings.locator('tr[data-sort-id]').evaluateAll(rows => rows.map(r => (r as HTMLElement).dataset.sortId));
  await expect(settings.locator('tr[data-sort-id="style"]')).toBeVisible();  // the list drawn before it is read
  const before = await names(), at = before.indexOf('style');
  await settings.getByRole('button', { name: 'Move Style' }).focus();
  await page.keyboard.press('ArrowUp');
  await expect.poll(async () => (await names()).indexOf('style')).toBe(at - 1);
  await expect(settings.getByRole('button', { name: 'Move Style' })).toBeFocused();
  await page.keyboard.press('ArrowUp');  // twice quickly: the handle keeps the focus through each move, and both are kept
  await page.keyboard.press('ArrowUp');
  await expect.poll(async () => (await names()).indexOf('style')).toBe(at - 3);
  // saved in that order, not only shown: the server has it before the page is read again
  const saved = async () => ((await (await page.request.get('/api/attributes')).json()).attributes as { id: string; fixed: boolean }[])
    .filter(x => !x.fixed).map(x => x.id).indexOf('style');
  await expect.poll(saved).toBe(at - 3);
  await page.reload();
  await openMenu(page, 'Settings');
  await settings.getByRole('tab', { name: 'Attributes', exact: true }).click();
  await expect.poll(async () => (await names()).indexOf('style')).toBe(at - 3);
  await settings.getByRole('button', { name: 'Move Style' }).focus();
  await page.keyboard.press('ArrowDown');
  await expect.poll(async () => (await names()).indexOf('style')).toBe(at - 2);
  await expect(settings.getByRole('button', { name: 'Move Style' })).toBeFocused();
  await page.screenshot({ path: 'test-results/attributes-settings.png', fullPage: false });
  await settings.getByRole('button', { name: 'Delete' }).click();
  await page.getByRole('dialog', { name: 'Delete Style?' }).getByRole('button', { name: 'Delete' }).click();
  await expect(settings.getByRole('cell', { name: 'Style', exact: true })).toHaveCount(0);
});

test('an extension installed from a file: a new type with its own look, then removed', async ({ page }) => {
  const { execSync } = await import('child_process');
  const zip = execSync('cd ../examples/extensions/palette && python3 -c "import io,zipfile,os,sys;b=io.BytesIO();z=zipfile.ZipFile(b,\'w\');[z.write(f) for f in os.listdir(\'.\')];z.close();sys.stdout.buffer.write(b.getvalue())"');
  await openMenu(page, 'Settings');
  const settings = page.getByRole('dialog', { name: 'Settings' });
  await settings.getByRole('tab', { name: 'Extensions', exact: true }).click();
  const chooser = page.waitForEvent('filechooser');
  await settings.getByRole('button', { name: 'Install from a file...' }).click();
  await (await chooser).setFiles({ name: 'palette.zip', mimeType: 'application/zip', buffer: zip });
  await page.getByRole('dialog', { name: 'Install an extension?' }).getByRole('button', { name: 'Install' }).click();
  await expect(settings.getByRole('cell', { name: /^Palette/ }).first()).toBeVisible();
  await page.keyboard.press('Escape');

  await cards(page).first().click({ button: 'right' });
  await menu(page).getByText('Attributes...').click();
  const win = page.getByRole('dialog', { name: 'Attributes' });
  await win.getByLabel('Main colour').fill('#aa3300');  // the extension's editor: the browser's colour picker
  await win.getByRole('button', { name: 'Save' }).click();
  await expect(win).toHaveCount(0);
  const swatch = page.getByRole('complementary').first().getByRole('button', { name: 'Main colour #aa3300' });  // the extension's filter
  await swatch.click();
  await expect(cards(page)).toHaveCount(1);
  await swatch.click();
  await expect(page.getByText('28 images')).toBeVisible();

  await openMenu(page, 'Settings');
  await settings.getByRole('tab', { name: 'Extensions', exact: true }).click();
  await settings.getByRole('row', { name: /Palette/ }).getByRole('button', { name: 'Remove' }).click();
  await page.getByRole('dialog', { name: 'Remove Palette?' }).getByRole('button', { name: 'Remove' }).click();
  await expect(settings.getByRole('cell', { name: /^Palette/ })).toHaveCount(0);
});

test('an extension switched off: what it adds goes at once, and comes back', async ({ page, request }) => {
  await page.route(/\/api\/images\/\d+(\?|$)/, async r => {
    const got = await answered(r); if (!got?.body) return;
    await r.fulfill({ response: got.res, json: { ...got.body, fps: 8, frame_count: 16, frames: [] } });
  });
  await cards(page).first().click();
  const trim = page.locator('[data-viewer] button', { hasText: /^Trim$/ });  // (behind a window it has no role)
  await expect(trim).toBeVisible();
  try {
    await openMenu(page, 'Settings');
    const settings = page.getByRole('dialog', { name: 'Settings' });
    await settings.getByRole('tab', { name: 'Extensions', exact: true }).click();
    const on = settings.getByRole('row', { name: /^Trim/ }).getByRole('switch', { name: 'Use Trim' });
    await on.press('Space');
    await expect(trim).toHaveCount(0);  // the panel is open behind the window: nothing is loaded again
    await on.press('Space');
    await expect(trim).toHaveCount(1);
  } finally { await request.put('/api/extensions/trim', { data: { enabled: true } }); }
});

test('a collection given to a prompt from one of its images: every image of it shown as it is now, dimmed', async ({ page, request }) => {
  const items: { id: number; prompt_hash: string | null }[] = (await (await request.get('/api/images', { params: { limit: 200 } })).json()).items;
  const by = new Map<string, number>();
  for (const x of items) if (x.prompt_hash) by.set(x.prompt_hash, (by.get(x.prompt_hash) ?? 0) + 1);
  const [hash, n] = [...by.entries()].sort((a, b) => b[1] - a[1])[0];
  expect(n).toBeGreaterThan(1);
  const other = [...items].reverse().find(x => x.prompt_hash !== hash)!;  // the oldest of another prompt: the collection keeps it, the filter stays
  await request.put('/api/attributes/collection/values', { data: { prompts: [hash], value: 'dim/before' } });
  await request.put('/api/attributes/collection/values', { data: { images: [other.id], value: 'dim/before' } });
  try {
    await page.reload();
    const side = page.getByRole('complementary').first();
    await side.getByLabel('Search collection').fill('dim');
    await side.getByRole('option', { name: /^dim\/before/ }).click();
    await expect(cards(page)).toHaveCount(n + 1);
    await cards(page).first().click({ button: 'right' });  // the newest: one of the prompt's
    await menu(page).getByText('Attributes...').click();
    const win = page.getByRole('dialog', { name: 'Attributes' });
    await win.getByLabel('Collection').fill('dim/after');
    await win.getByRole('button', { name: 'Save' }).click();
    await expect(win).toHaveCount(0);
    await expect(cards(page).filter({ hasText: 'Filtered out' })).toHaveCount(n);  // all of the prompt's, in place
    await expect(cards(page).filter({ hasText: 'after' })).toHaveCount(n);  // each with its collection as it is now
    await page.getByRole('button', { name: 'Not dim/before' }).click({ force: true });
  } finally {
    await request.put('/api/attributes/collection/values', { data: { prompts: [hash], value: null } });
    await request.put('/api/attributes/collection/values', { data: { images: [other.id], inherit: true } });
  }
});

test('a card changed out of the filters stays where it is, dimmed, until the gallery is refreshed', async ({ page, request }) => {
  const ids = (await (await request.get('/api/images', { params: { sort: 'old', limit: 2 } })).json()).items.map((x: { id: number }) => x.id);
  await request.post('/api/images/rate', { data: { ids, stars: 4 } });
  try {
    await page.reload();
    const four = page.getByRole('button', { name: /^★★★★ \d+$/ });  // the sidebar's 4-star filter
    await four.click();  // only the 4-star ones
    await expect(cards(page)).toHaveCount(2);
    await details(cards(page).first());
    await page.keyboard.press('1');  // one star now: out of this view
    await expect(cards(page).first().getByText('Filtered out')).toBeVisible();
    await expect(cards(page)).toHaveCount(2);  // still there: nothing moved
    await page.keyboard.press('4');  // back: in the view again
    await expect(page.getByText('Filtered out')).toHaveCount(0);
    await page.keyboard.press('2');
    await expect(cards(page).first().getByText('Filtered out')).toBeVisible();
    await four.click();  // the filters change: the gallery as it is now
    await four.click();
    await expect(cards(page)).toHaveCount(1);
    await expect(page.getByText('Filtered out')).toHaveCount(0);
  } finally {
    await request.post('/api/images/rate', { data: { ids, stars: 0 } });
  }
});

test('the side panel\'s image changed out of the filters: when the list is read again the panel is on the image after it, not the first', async ({ page, request }) => {
  const all = (await (await request.get('/api/images', { params: { sort: 'old', limit: 4 } })).json()).items.map((x: { id: number }) => x.id);
  const ids = all.slice(0, 3), other = all[3];
  await request.post('/api/images/rate', { data: { ids, stars: 4 } });
  try {
    await page.reload();
    await page.getByRole('button', { name: /^★★★★ \d+$/ }).click();  // only the 4-star ones
    await expect(cards(page)).toHaveCount(3);
    const third = await cards(page).nth(2).getAttribute('aria-label');  // (which image a card is: its name says its hash and seed)
    await details(cards(page).nth(1));
    await page.keyboard.press('1');  // the second one: out of this view (as marking a flagged image clean, in a view of flagged ones)
    await expect(cards(page).nth(1).getByText('Filtered out')).toBeVisible();
    await expect(cards(page).nth(1)).toHaveAttribute('data-current', 'true');  // it stays, with the panel on it, until the list is read again
    await request.post('/api/images/rate', { data: { ids: [other], stars: 2 } });  // something changes elsewhere: the gallery reads its list again
    await expect(cards(page)).toHaveCount(2);
    await expect(cards(page).nth(1)).toHaveAttribute('data-current', 'true');  // the one that came after it
    expect(third).toBeTruthy();
    expect(await cards(page).nth(1).getAttribute('aria-label')).toBe(third);
    await expect(cards(page).first()).not.toHaveAttribute('data-current', 'true');
  } finally {
    await request.post('/api/images/rate', { data: { ids: all, stars: 0 } });
  }
});

test('inspect: what runs on this hardware is picked, the rest says why; a run sets Checked and shows what was found', async ({ page, request }) => {
  test.setTimeout(60_000);
  await cards(page).first().click({ button: 'right' });
  await page.getByRole('menuitem', { name: 'Inspect...' }).click();
  const win = page.getByRole('dialog', { name: 'Inspect' });
  await expect(win.getByText('Engine on the processor, no GPU')).toBeVisible();
  await expect(win.getByRole('checkbox', { name: 'Counts' })).toBeChecked();   // cheap: fine here, so picked
  await expect(win.getByRole('checkbox', { name: 'MagicAssessor' })).toBeDisabled();
  await expect(win.locator('[data-checker="magicassessor"]').getByText(/Needs a GPU\. On the processor it takes minutes per image\./)).toBeVisible();
  await expect(win.locator('[data-checker="hadm"]').getByText(/no licence/)).toBeVisible();
  const queue = win.getByRole('button', { name: 'Queue', exact: true });
  await expect(queue).toBeDisabled();   // its detectors are not downloaded yet, and the window says so
  await expect(win.getByRole('alert')).toHaveText(/^Counts needs .*\. Download it first, or untick Counts\.$/);
  await win.locator('[data-checker="counts"]').getByRole('button', { name: 'Download' }).click();
  await expect(win.locator('[data-checker="counts"]').getByRole('button', { name: 'Download' })).toHaveCount(0, { timeout: 15_000 });
  await expect(queue).toBeEnabled();
  await request.post('/api/test/engine?paused=false&seconds=0.2');
  try {
    await queue.click();
    await expect(page.getByText('1 image queued.')).toBeVisible();
    await expect.poll(async () => (await (await request.get('/api/images', { params: { checked: ['clean'] } })).json()).total, { timeout: 15_000 }).toBe(1);
    await details(cards(page).first());
    const panel = page.locator('[data-checker="counts"]').filter({ hasText: 'No flaws found' });
    await expect(panel).toBeVisible();
    await expect(panel.getByText('1 person, 2 hands, 1 face.')).toBeVisible();
    // the same check again: done already, nothing is queued
    await cards(page).first().click({ button: 'right' });
    await page.getByRole('menuitem', { name: 'Inspect...' }).click();
    await queue.click();
    await expect(page.getByText('0 images queued. 1 skipped.')).toBeVisible();
    // other settings: one question; keeping the results queues nothing, checking again queues the image
    const counts = win.locator('[data-checker="counts"]');
    await counts.getByText('Options').click();
    await counts.getByRole('textbox', { name: 'People confidence' }).fill('0.6');
    await queue.click();
    const q = page.getByRole('dialog', { name: 'Check again with the new settings?' });
    await expect(q.getByText('Counts already checked 1 of these images with other settings.', { exact: false })).toBeVisible();
    // each answer waited for itself: the same notice from before may still be on screen
    const answer = (again: boolean) => page.waitForResponse(r => r.url().endsWith('/api/inspect') && r.request().method() === 'POST'
      && r.request().postDataJSON()?.again === again);
    const kept = answer(false);
    await q.getByRole('button', { name: 'Keep results' }).click();
    expect((await (await kept).json()).sent).toBe(0);
    await expect(page.getByText('0 images queued. 1 skipped.').last()).toBeVisible();
    await request.post('/api/test/engine?paused=true');  // (the job stays at work: its side panel is looked at)
    await queue.click();
    const checked = answer(true);
    await q.getByRole('button', { name: 'Check again' }).click();
    expect((await (await checked).json()).sent).toBe(1);
    await expect(page.getByText('1 image queued.').last()).toBeVisible();
    // the job's side panel, from the Queue: an Inspect job has no model or prompt to show. It says which file it
    // looks at (to open it from there), and each checker with its settings and how far it is
    await expect(win).toHaveCount(0);  // queued: the window closes by itself
    await page.keyboard.press('Escape');  // (the gallery's side panel, from before)
    await page.getByRole('tab', { name: /^Queue/ }).click();
    await page.getByRole('button', { name: 'Side panel' }).first().click();
    const side = page.getByRole('complementary', { name: 'Details' });
    await expect(side.getByText(/^Inspect · /)).toBeVisible();
    await expect(side.getByText('no sampler', { exact: false })).toHaveCount(0);
    await expect(side.getByText(/^1 file/)).toBeVisible();
    const check = side.locator('[data-checker="counts"]');
    await expect(check.getByText('Counts', { exact: true })).toBeVisible();
    await expect(check.getByText(/^(Waiting|Running|Done)$/).or(check.getByText('No flaws found'))).toBeVisible();
    await expect(check.getByText('People confidence')).toBeVisible();
    await expect(side.getByRole('button', { name: 'New task...' })).toHaveCount(0);   // nothing New task could open
    await side.getByRole('button', { name: /^Open / }).click();                        // the file it looks at
    await expect(side.locator('[data-checker="counts"]').filter({ hasText: 'No flaws found' })).toBeVisible();  // that image's own details
  } finally {
    await request.post('/api/test/engine?paused=true');
  }
});

test('Flaws: several can be picked, each taken out on its own, and all cleared; Checked can be emptied too', async ({ page, request }) => {
  const flawsOf = async () => (await (await request.get('/api/images', { params: { limit: 1 } })).json()).items[0].attrs?.flaws?.value ?? [];
  const open = async () => {
    await cards(page).first().click({ button: 'right' });
    await page.getByRole('menuitem', { name: 'Attributes...' }).click();
    return page.getByRole('dialog', { name: 'Attributes' });
  };
  let win = await open();
  await win.locator('.mantine-MultiSelect-input').click();
  await page.getByRole('option', { name: 'hands', exact: true }).click();
  await page.getByRole('option', { name: 'face', exact: true }).click();   // the list stays open: one more
  await page.keyboard.press('Escape');   // closes the list, not the window
  await expect(page.getByRole('option', { name: 'face', exact: true })).toHaveCount(0);
  await win.getByLabel('Checked', { exact: true }).click();
  await page.getByRole('option', { name: 'flagged', exact: true }).click();
  await win.getByRole('button', { name: 'Save' }).click();
  await expect.poll(flawsOf).toEqual(['hands', 'face']);
  // one of them out, by its own ×
  win = await open();
  const field = win.locator('.mantine-MultiSelect-root');
  await expect(field.locator('.mantine-Pill-label')).toHaveText(['hands', 'face']);
  await field.locator('.mantine-Pill-root').filter({ hasText: 'hands' }).locator('button').click({ force: true });
  await win.getByRole('button', { name: 'Save' }).click();
  await expect.poll(flawsOf).toEqual(['face']);
  // all of them, and Checked with them: the image is as if never inspected
  win = await open();
  await win.locator('.mantine-MultiSelect-section button').click({ force: true });
  await win.locator('.mantine-Select-section button').click({ force: true });
  await win.getByRole('button', { name: 'Save' }).click();
  await expect.poll(flawsOf).toEqual([]);
  expect((await (await request.get('/api/images', { params: { limit: 1 } })).json()).items[0].attrs?.checked?.value ?? null).toBeNull();
});

test('Tools > Inspect: each checker by default, its options kept per user', async ({ page }) => {
  await openMenu(page, 'Tools');
  await page.getByRole('navigation', { name: 'Sections' }).getByText('Inspect', { exact: true }).click();
  const counts = page.locator('[data-checker="counts"]');
  await expect(counts.getByLabel('Counts by default')).toHaveValue('Auto: on');
  await expect(page.locator('[data-checker="magicassessor"]').getByLabel('MagicAssessor by default')).toHaveValue('Auto: off');
  await counts.getByLabel('Counts by default').click();
  await page.getByRole('option', { name: 'Never' }).click();
  await expect(counts.getByLabel('Counts by default')).toHaveValue('Never');
  await page.reload();
  await openMenu(page, 'Tools');
  await page.getByRole('navigation', { name: 'Sections' }).getByText('Inspect', { exact: true }).click();
  await expect(page.locator('[data-checker="counts"]').getByLabel('Counts by default')).toHaveValue('Never');
});

test('enhance: people, with the sampling and the upscaling set in the window; hands say what is missing, with a Download beside it', async ({ page, request }) => {
  await cards(page).nth(3).click({ button: 'right' });
  await menu(page).getByText('Enhance', { exact: true }).hover();
  await expect(menu(page).getByText('Everything...')).toBeVisible();
  await page.getByRole('menuitem', { name: 'People...' }).click();
  const win = page.getByRole('dialog', { name: /Enhance · People/ });
  await win.getByRole('button', { name: 'More settings' }).click();  // the sampler: kept in More settings by default
  const more = page.getByRole('dialog', { name: 'More settings' });
  await expect(more.getByLabel('Sampler')).toBeVisible();   // settable whatever the model
  await more.getByRole('button', { name: 'Done' }).click();
  await win.getByLabel('Steps').fill('6');
  await win.getByLabel('CFG').fill('1');
  await expect(win.getByLabel('Upscale model')).toHaveCount(0);  // upscaling: offered, off until asked for
  await win.getByText('Upscale', { exact: true }).last().click();
  await expect(win.getByLabel('Scale')).toBeVisible();
  // changed: a click outside, Esc, its X or Close asks before the changes are lost
  const discard = page.getByRole('dialog', { name: 'Discard your changes?' });
  await page.mouse.click(4, 4);
  await expect(discard).toBeVisible();
  await discard.getByRole('button', { name: 'Keep editing' }).click();
  await expect(win).toBeVisible();
  await win.getByRole('button', { name: 'Close', exact: true }).click();
  await discard.getByRole('button', { name: 'Keep editing' }).click();
  await expect(win.getByLabel('Steps')).toHaveValue('6');  // as it was
  await win.getByRole('button', { name: 'Queue', exact: true }).click();
  await expect(page.getByText('1 People job queued.')).toBeVisible();
  await expect(discard).toHaveCount(0);  // queued: it closes without asking
  const q = await (await request.get('/api/queue')).json();
  expect(q.running.length + q.pending.length).toBe(1);
  // opened again: Upscale is as last chosen (a person has their way, and is not asked each time), and that is no change to lose
  await cards(page).nth(3).click({ button: 'right' });
  await menu(page).getByText('Enhance', { exact: true }).hover();
  await page.getByRole('menuitem', { name: 'People...' }).click();
  await expect(win.getByLabel('Scale')).toBeVisible();
  await win.getByRole('button', { name: 'Close', exact: true }).click();
  await expect(discard).toHaveCount(0);
  await expect(win).toHaveCount(0);
  await cards(page).nth(3).click({ button: 'right' });
  await menu(page).getByText('Enhance', { exact: true }).hover();
  await page.getByRole('menuitem', { name: 'Hands...' }).click();
  const hands = page.getByRole('dialog', { name: /Enhance · Hands/ });
  await expect(hands.getByText('hand_yolov8s.pt')).toBeVisible();
  // a missing detector is downloaded from where it is asked for, into its folder
  await page.route('**/api/manager/downloads', r => r.request().method() === 'POST'
    ? r.fulfill({ json: { id: 'd1', url: 'https://x', folder: 'ultralytics/bbox', filename: 'hand_yolov8s.pt', state: 'downloading', done: 0, total: 0, error: null, started: 0 } })
    : r.continue());
  const sent = page.waitForRequest(r => r.url().endsWith('/api/manager/downloads') && r.method() === 'POST');
  await hands.getByRole('button', { name: 'Download', exact: true }).click();
  expect((await sent).postDataJSON()).toMatchObject({ folder: 'ultralytics/bbox', filename: 'hand_yolov8s.pt' });
  await page.mouse.click(4, 4);  // nothing changed: it closes at once
  await expect(hands).toHaveCount(0);
  await expect(discard).toHaveCount(0);
});

test('selecting: a click opens the side panel; Select or Ctrl adds, Shift takes the rectangle of the grid, a click outside or Esc clears', async ({ page }) => {
  await page.setViewportSize({ width: 1500, height: 900 });
  await page.goto('/#tab=gallery');
  const picked = page.locator('[data-gallery] [data-picked]'), panel = page.getByRole('complementary', { name: 'Details' });
  await expect(cards(page).nth(8)).toBeVisible();
  const at = async (i: number) => { const b = (await cards(page).nth(i).boundingBox())!; return { x: Math.round(b.x), y: Math.round(b.y) }; };
  const first = await at(0);
  let cols = 1;
  while ((await at(cols)).y === first.y) cols++;  // how many cards the first row holds
  expect(cols).toBeGreaterThan(2);
  await cards(page).nth(0).click({ position: { x: 24, y: 24 } });
  await expect(panel).toBeVisible();  // a click opens the side panel; it selects nothing
  await expect(picked).toHaveCount(0);
  await page.keyboard.press('Escape');
  await expect(panel).toHaveCount(0);
  await pick(cards(page).nth(0));  // its Select button
  await expect(picked).toHaveCount(1);
  await expect(panel).toHaveCount(0);
  await expect(cards(page).nth(0).getByRole('button', { name: 'Selected' })).toBeVisible();
  await cards(page).nth(2).hover();  // Ctrl or Shift held: Select is out of the way, and a click on the caption selects
  await expect(cards(page).nth(2).locator('[data-select]')).toHaveCSS('opacity', '1');
  await page.keyboard.down('Control');
  await expect(cards(page).nth(2).locator('[data-select]')).toHaveCSS('opacity', '0');
  await cards(page).nth(2).locator('[class*="cap"]').click({ modifiers: ['Control'] });
  await expect(picked).toHaveCount(2);
  await cards(page).nth(2).locator('[class*="cap"]').click({ modifiers: ['Control'] });
  await page.keyboard.up('Control');
  await expect(picked).toHaveCount(1);
  await expect(cards(page).nth(2).locator('[data-select]')).toHaveCSS('opacity', '1');
  await pick(cards(page).nth(1));  // another: added
  await expect(picked).toHaveCount(2);
  await pick(cards(page).nth(1));  // again: taken out
  await expect(picked).toHaveCount(1);
  await expect(cards(page).nth(0)).toHaveAttribute('data-picked', /./);
  await page.keyboard.press('Escape');
  await pick(cards(page).nth(0));
  await cards(page).nth(cols + 1).click({ modifiers: ['Shift'] });  // one row down, one column right: a 2 × 2 rectangle, not a row and a bit
  await expect(picked).toHaveCount(4);
  for (const i of [0, 1, cols, cols + 1]) await expect(cards(page).nth(i)).toHaveAttribute('data-picked', /./);
  await cards(page).nth(cols).click({ modifiers: ['Shift'] });  // from the same start, straight down: one column
  await expect(picked).toHaveCount(2);
  await cards(page).nth(2).click({ modifiers: ['Control'] });  // added
  await expect(picked).toHaveCount(3);
  await details(cards(page).nth(3));  // a click opens the side panel and leaves the selection as it is
  await expect(panel).toBeVisible();
  await expect(picked).toHaveCount(3);
  await page.keyboard.press('Escape');  // the side panel first
  await expect(panel).toHaveCount(0);
  await expect(picked).toHaveCount(3);
  await page.keyboard.press('Escape');  // then the selection
  await expect(picked).toHaveCount(0);
  await pick(cards(page).nth(0));
  const one = (await cards(page).nth(0).boundingBox())!;
  await page.mouse.click(one.x + one.width + 6, one.y + 30);  // between two cards: on none
  await expect(picked).toHaveCount(0);
});

test('the side panel is its tab\'s own: a queued job\'s has no picture box, opened from its row; the gallery keeps its own', async ({ page, request }) => {
  await request.put('/api/queue/paused', { data: { paused: true } });
  const items = (await (await request.get('/api/images', { params: { limit: 5, meta: 'with' } })).json()).items;
  const made = await (await request.post('/api/gen/submit', { data: { image_id: items[0].id, seed_mode: 'list', seed_spec: '987001' } })).json();
  try {
    await page.goto('/#tab=gallery');
    const panel = page.getByRole('complementary', { name: 'Details' });
    await details(page.locator('[data-i]:not([data-making])').first());
    await expect(panel.locator('img[data-main]')).toBeVisible();
    await page.getByRole('tab', { name: 'Queue' }).click();
    await expect(panel).toHaveCount(0);  // the gallery's panel stays in the gallery
    const row = page.locator(`tr[data-id="${made.prompt_ids[0]}"]`);
    await row.getByRole('button', { name: 'Side panel' }).click();
    await expect(panel.getByText('Queued', { exact: true })).toBeVisible();
    await expect(panel.locator('img')).toHaveCount(0);  // no picture yet: no box for one
    expect((await panel.boundingBox())!.width).toBeLessThan(520);
    await expect(row).not.toHaveAttribute('data-sel', /./);  // the button is not a click on the row
    await page.getByRole('tab', { name: 'Gallery' }).click();
    await expect(panel.locator('img[data-main]')).toBeVisible();  // as it was left
    await page.getByRole('tab', { name: 'Queue' }).click();
    await expect(panel.getByText('Queued', { exact: true })).toBeVisible();  // and the queue's, as it was left
    await request.post('/api/queue/cancel', { data: { ids: made.prompt_ids } });
    await expect(panel).toHaveCount(0);  // its job cancelled: nothing left to show
  } finally {
    await request.post('/api/queue/cancel', { data: { ids: made.prompt_ids } });
    await request.put('/api/queue/paused', { data: { paused: false } });
  }
});

test('a server that does not answer: the page says it is trying again, without guessing why, and comes up by itself', async ({ page, context }) => {
  let down = true, asked = 0;
  await context.route(/\/api\/access(\?.*)?$/, r => { asked++; return down ? r.fulfill({ status: 502, body: 'Bad Gateway' }) : r.continue(); });
  await page.reload();  // the page starts while the server is away
  // it answered on this device before: the page opens on what it has, and says the server is away (app/offline.ts)
  await expect(page.getByRole('tab', { name: 'Gallery' })).toBeVisible({ timeout: 15_000 });
  await expect(page.getByRole('status').filter({ hasText: 'ComfyShelf is not reachable. Trying again…' })).toBeVisible();
  await expect(page.getByText('Connecting to ComfyShelf')).toHaveCount(0);
  // a device it never answered on has no page to open: it waits, saying so
  await page.evaluate(() => localStorage.removeItem('comfyshelf.access'));
  await page.reload();
  await expect(page.getByText('Connecting to ComfyShelf')).toBeVisible({ timeout: 15_000 });
  await expect(page.getByText('ComfyShelf is not reachable. Trying again…')).toBeVisible();  // what is known, and no guess at why
  await expect(page.getByText(/restarting|starting/)).toHaveCount(0);
  await expect(page.getByText("Can't reach ComfyShelf")).toHaveCount(0);
  expect(asked).toBeGreaterThan(0);
  // this device's own connection gone: the one cause the page can know, and says
  await context.setOffline(true);
  await expect(page.getByText('This device is offline. Trying again…')).toBeVisible();
  await context.setOffline(false);
  await expect(page.getByText('ComfyShelf is not reachable. Trying again…')).toBeVisible();
  down = false;
  await expect(cards(page).first()).toBeVisible({ timeout: 15_000 });  // no button pressed
});

test('a stack: a click opens it, Select or Ctrl+click picks it whole; the arrows open it, walk through it and close it behind them', async ({ page }) => {
  await page.getByRole('button', { name: 'Stack by' }).click();  // Stack by
  await page.getByRole('menuitemcheckbox', { name: 'CFG' }).click();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('menuitemcheckbox', { name: 'CFG' })).toBeHidden();
  await page.mouse.move(2, 2);
  const counts = page.locator('button[title*=" variations: "]');
  await expect(counts.first()).toBeVisible();
  const n = Number(await counts.first().textContent());
  expect(n).toBeGreaterThan(1);
  const stack = counts.first().locator('..'), top = stack.locator('[data-i]').first(), panel = page.locator('[data-stack-panel]');
  await top.click({ modifiers: ['Control'], position: { x: 20, y: 20 } });  // the whole stack, as one cell
  await expect(panel).toHaveCount(0);
  await expect(page.getByText(`${n} selected`)).toBeVisible();
  await page.keyboard.press('Escape');
  await top.click({ position: { x: 20, y: 20 } });  // a plain click opens it
  await expect(panel).toHaveAttribute('data-pinned', /./);
  await page.keyboard.press('Escape');
  await expect(panel).toHaveCount(0);
  // its Select button picks it whole too
  await top.hover({ position: { x: 20, y: 20 } });
  await top.locator('[data-select]').click();
  await expect(panel).toHaveCount(0);
  await expect(page.getByText(`${n} selected`)).toBeVisible();
  await page.keyboard.press('Escape');
  // the arrows walk through it: reaching it opens it (not pinned), past its end it closes and they go on
  const current = panel.locator('[data-i][data-current]');
  await page.keyboard.press('ArrowRight');  // from the stack (its card was the last one acted on): the next cell
  await expect(stack.locator('[data-i][data-current]')).toHaveCount(0);
  await page.keyboard.press('ArrowLeft');  // back onto the stack: it opens, at its last card
  await expect(panel.locator('[data-i]')).toHaveCount(n);
  const mine = (await panel.locator('[data-i] img').first().getAttribute('src'))!, ours = panel.locator(`img[src="${mine}"]`);
  await expect(panel.getByRole('button', { name: 'Pin' })).toBeVisible();  // open for the walk, not held
  await expect(panel.locator('[data-i]').last()).toHaveAttribute('data-current', /./);
  const seen = new Set<string>([(await current.getAttribute('data-i'))!]);
  for (let k = 1; k < n; k++) {
    await page.keyboard.press('ArrowLeft');
    await expect(current).toHaveCount(1);  // still in the stack
    seen.add((await current.getAttribute('data-i'))!);
  }
  expect(seen.size).toBe(n);  // every card of it, each once
  for (let k = 1; k < n; k++) await page.keyboard.press('ArrowRight');
  await expect(panel.locator('[data-i]').last()).toHaveAttribute('data-current', /./);
  await page.keyboard.press('ArrowRight');  // past its last card: it closes, and the next cell is the current one (a stack too: that one opens)
  await expect(ours).toHaveCount(0);
  // pinned by hand, the arrows stay in
  await page.keyboard.press('ArrowLeft');
  await expect(ours).toHaveCount(1);
  await panel.getByRole('button', { name: 'Pin' }).click();
  await expect(panel.getByRole('button', { name: 'Unpin' })).toBeVisible();
  await page.keyboard.press('ArrowRight');
  await page.keyboard.press('ArrowRight');
  await expect(panel).toBeVisible();
  await expect(panel.locator('[data-i]').last()).toHaveAttribute('data-current', /./);
  await page.keyboard.press('Escape');
  await expect(panel).toHaveCount(0);
  // opened by the arrows (a swipe on a phone walks the same way): the browser's Back closes it, and the gallery stays
  await page.keyboard.press('ArrowRight');
  await page.keyboard.press('ArrowLeft');
  await expect(ours).toHaveCount(1);
  await page.goBack();
  await expect(panel).toHaveCount(0);
  await expect(stack).toBeVisible();
  // walked into with the side panel open: one Back closes the side panel and the stack together, and the gallery stays
  const details = page.getByRole('complementary', { name: 'Details' });
  await page.keyboard.press('ArrowRight');
  await page.keyboard.press('Enter');
  await expect(details).toBeVisible();
  await page.keyboard.press('ArrowLeft');
  await expect(ours).toHaveCount(1);
  await page.goBack();
  await expect(details).toHaveCount(0);
  await expect(ours).toHaveCount(0);
  await expect(stack).toBeVisible();
  // and Esc on the side panel does the same
  await page.keyboard.press('Enter');
  await expect(details).toBeVisible();
  await page.keyboard.press('ArrowRight');
  await page.keyboard.press('ArrowLeft');
  await expect(ours).toHaveCount(1);
  await page.keyboard.press('Escape');
  await expect(details).toHaveCount(0);
  await expect(ours).toHaveCount(0);
  // both their steps are out of the history: the next Back is not spent on nothing
  await expect.poll(() => page.evaluate(() => (history.state?.top ? history.state.layers : 0) as number)).toBe(0);
});

test('tags: Enter or Tab makes the typed word a tag and keeps the field; with nothing typed they act as usual', async ({ page }) => {
  await cards(page).first().click({ button: 'right' });
  await menu(page).getByText('Attributes...').click();
  const win = page.getByRole('dialog', { name: 'Attributes' }), tags = win.getByLabel('Tags');
  const before = await win.locator('.mantine-TagsInput-pill').count();
  await tags.fill('alpha-tag');
  await page.keyboard.press('Enter');
  await expect(win).toBeVisible();  // not the window's Save
  await expect(win.locator('.mantine-TagsInput-pill')).toHaveCount(before + 1);
  await expect(tags).toBeFocused();
  await page.keyboard.type('beta-tag');
  await page.keyboard.press('Tab');
  await expect(win.locator('.mantine-TagsInput-pill')).toHaveCount(before + 2);
  await expect(tags).toBeFocused();  // still here, for the next one
  await page.keyboard.press('Tab');  // nothing typed: Tab moves on
  await expect(tags).not.toBeFocused();
  await page.keyboard.press('Escape');
});

test('what the Grid stacks by is the Grid\'s, what the Matrix stacks by is the Matrix\'s', async ({ page }) => {
  await page.getByRole('button', { name: 'Stack by' }).click();  // in the Grid
  await page.getByRole('menuitemcheckbox', { name: 'CFG' }).click();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('button', { name: 'Stack by' })).toContainText('CFG');
  await page.getByText('Matrix', { exact: true }).click();
  await expect(page.getByRole('button', { name: 'Stack by' })).toContainText('none');  // the Matrix has its own: none yet
  await page.getByRole('button', { name: 'Stack by' }).click();
  await page.getByRole('menuitemcheckbox', { name: 'Steps' }).click();
  await page.keyboard.press('Escape');
  await page.getByText('Grid', { exact: true }).click();
  await expect(page.getByRole('button', { name: 'Stack by' })).toContainText('CFG');  // as the Grid was left
  await page.getByText('Matrix', { exact: true }).click();
  await expect(page.getByRole('button', { name: 'Stack by' })).toContainText('steps');
  await page.getByRole('button', { name: 'Stack by' }).click();  // back to none in both, for the tests after this one
  await page.getByRole('menuitemcheckbox', { name: 'Steps' }).click();
  await page.keyboard.press('Escape');
  await page.getByText('Grid', { exact: true }).click();
  await page.getByRole('button', { name: 'Stack by' }).click();
  await page.getByRole('menuitemcheckbox', { name: 'CFG' }).click();
  await page.keyboard.press('Escape');
});

test('the Matrix: Shift+click down a column takes the cells of that column, not the rows whole', async ({ page }) => {
  await page.setViewportSize({ width: 1500, height: 900 });
  await page.getByText('Matrix', { exact: true }).click();
  const table = page.locator('[data-gallery] table');
  await expect(table.locator('[data-i]').first()).toBeVisible();
  // the table as drawn: which cards each cell holds, once the Matrix's own page has arrived (nothing loading) and
  // two reads agree (a slow machine can show the previous list a while)
  const drawn = () => table.evaluate(t => [...(t as HTMLTableElement).rows].map(tr => [...tr.cells].map(td => td.tagName === 'TD' ? [...td.querySelectorAll('[data-i]')].map(c => (c as HTMLElement).dataset.i!) : null)));
  const view = page.locator('section[data-scroll]').first();
  let was = '';
  await expect.poll(async () => {
    const now = (await view.getAttribute('data-loading')) ? 'loading' : JSON.stringify(await drawn()), same = now === was && now !== 'loading';
    was = now; return same;
  }, { intervals: [300] }).toBe(true);
  const grid = JSON.parse(was) as (string[] | null)[][];
  const rows = grid.map((r, i) => ({ i, tds: r })).filter(r => r.tds.some(c => c && c.length));
  const cols = [...new Set(rows.flatMap(r => r.tds.map((c, k) => c && c.length ? k : -1).filter(k => k >= 0)))].sort((a, b) => a - b);
  expect(rows.length).toBeGreaterThan(1);
  expect(cols.length).toBeGreaterThan(1);
  // from the first cell of a column to its last one
  const c0 = cols[cols.length - 1], c1 = c0;
  const first = rows.find(r => r.tds[c0]?.length)!, last = [...rows].reverse().find(r => r.tds[c1]?.length && r.i !== first.i)!;
  const card = (i: string) => table.locator(`[data-i="${i}"]`);
  await pick(card(first.tds[c0]![0]));
  await card(last.tds[c1]![0]).scrollIntoViewIfNeeded();
  await card(last.tds[c1]![0]).click({ modifiers: ['Shift'] });
  const [r0, r1] = [first.i, last.i].sort((a, b) => a - b);
  const want = grid.slice(r0, r1 + 1).flatMap(r => r[c0] ?? []).sort();
  const got = (await table.locator('[data-picked]').evaluateAll(cs => cs.map(c => (c as HTMLElement).dataset.i!))).sort();
  expect(got).toEqual(want);  // that column between the two rows: nothing from any other column
  expect(want.length).toBeLessThan(grid.slice(r0, r1 + 1).flatMap(r => r.flatMap(c => c ?? [])).length);  // (the rows hold more than that)
  // the selection bar's switch: Rows takes everything from one to the other in reading order
  const bar = page.getByRole('toolbar', { name: 'Selection' });
  await expect(bar.getByRole('button', { name: /Delete|Attributes|Collection/ })).toHaveCount(0);  // those are on the right click
  await bar.getByText('Rows', { exact: true }).click();
  await pick(card(first.tds[c0]![0]));
  await card(last.tds[c1]![0]).click({ modifiers: ['Shift'] });
  expect(await table.locator('[data-picked]').count()).toBeGreaterThan(want.length);
  await bar.getByText('Block', { exact: true }).click();
  await page.keyboard.press('Escape');
  await page.getByText('Grid', { exact: true }).click();
});

test('a drag that never ends does not freeze the queue: jobs cancelled afterwards leave the list', async ({ page }) => {
  await page.goto('/#tab=gallery');
  await page.locator('[data-gallery] [data-i]').first().click({ button: 'right' });
  await page.getByRole('menu').getByText('New task...').click();
  const dialog = page.getByRole('dialog');
  await dialog.getByRole('button', { name: /^Queue \d+ jobs/ }).click();
  await expect(page.getByText(/jobs queued/)).toBeVisible();
  await dialog.getByRole('button', { name: 'Close' }).click();
  await page.getByRole('tab', { name: /Queue/ }).click();
  const rows = page.locator('tr[data-job]');
  await expect(rows.first()).toBeVisible();
  const confirm = page.getByRole('dialog', { name: /Cancel \d+ jobs\?/ });
  // a drag whose end never reaches the row (the browser sends none when the row leaves the list mid-drag)
  await rows.nth(5).evaluate(e => e.dispatchEvent(new DragEvent('dragstart', { bubbles: true, dataTransfer: new DataTransfer() })));
  await page.mouse.move(300, 300); await page.mouse.move(320, 320);
  await rows.nth(1).click(); await rows.nth(3).click({ modifiers: ['Shift'] });
  const before = await rows.count();
  await page.keyboard.press(' ');  // Space: a new task from the selected jobs, as in the gallery
  await expect(dialog.getByRole('button', { name: /^Queue \d+ jobs/ })).toBeVisible();
  await dialog.getByRole('button', { name: 'Close' }).click();
  await expect(dialog).toHaveCount(0);
  await page.keyboard.press('Delete');
  await confirm.getByRole('button', { name: /Cancel 3 jobs/ }).click();
  await expect(page.getByText('3 jobs cancelled.')).toBeVisible();
  await expect(rows).toHaveCount(before - 3);
});

test('similar images: a view of its own over the gallery, whatever its filters; a slider for how close; Back returns to the gallery as it was', async ({ page }) => {
  await page.goto('/#tab=gallery');
  const cards = page.locator('[data-gallery] [data-i]');
  await expect(cards.first()).toBeVisible();
  const all = await cards.count();
  await expect.poll(async () => (await (await page.request.get('/api/similar/measures')).json())[2].ready).toBeGreaterThan(0);  // worked out in the background
  await page.reload();
  // the gallery narrowed by a filter: Similar does not go by it, and leaves it as it is
  await cards.first().click({ button: 'right' });
  await page.getByRole('menuitem', { name: 'Show only' }).hover();
  await page.getByRole('menuitem', { name: /^Seed / }).click();
  await expect.poll(() => cards.count()).toBeLessThan(all);
  const narrowed = await cards.count();
  const first = await cards.first().locator('img').getAttribute('src');
  await cards.first().click({ button: 'right' });
  await page.getByRole('menuitem', { name: 'Similar' }).hover();
  await expect(page.getByRole('menuitem', { name: 'Content' })).toBeDisabled();  // nothing scored here: nothing to compare
  await page.getByRole('menuitem', { name: 'Same picture' }).click();
  const chip = page.getByRole('group', { name: 'Similar' });
  await expect(chip).toBeVisible();
  await expect(cards.first().locator('img')).toHaveAttribute('src', first!);  // itself first: nothing is closer
  await expect(page.getByRole('button', { name: 'Sort by' })).toHaveText('Similarity');
  // anything goes at 0: every image of the library (not only the filter's), still the closest first
  await chip.getByRole('slider').focus();
  await page.keyboard.press('Home');
  await expect(chip).toContainText('0');
  await expect.poll(() => cards.count()).toBeGreaterThan(narrowed);
  await expect(cards.first().locator('img')).toHaveAttribute('src', first!);
  // another measure: its own setting again
  await chip.getByLabel('Measure').click();
  await page.getByRole('option', { name: 'Composition' }).click();
  await expect(chip).toContainText('70');
  // Back: the gallery as it was, its filter and its order
  await page.goBack();
  await expect(chip).toBeHidden();
  await expect.poll(() => cards.count()).toBe(narrowed);
  await expect(page.getByRole('button', { name: 'Sort by' })).toHaveText('Generated');
  // the side panel says how many images are like this one, by each measure; a click opens them
  await cards.first().hover();
  await cards.first().click({ position: { x: 24, y: 24 } });
  const panel = page.getByRole('complementary', { name: 'Details' });
  const same = panel.getByRole('button', { name: /^Same picture \d+$/ });
  await expect(same).toBeVisible();
  await expect(panel.getByRole('button', { name: /^Content/ })).toBeDisabled();
  await same.click();  // (the demo has several images that are one picture but for a word on it)
  await panel.getByRole('button', { name: 'Close', exact: true }).click();
  await expect(chip).toBeVisible();
  await chip.getByRole('button', { name: 'Close Similar' }).click();
  await expect(chip).toBeHidden();
  await expect.poll(() => cards.count()).toBe(narrowed);
});

test('doing things at once: a cancelled job and a deleted image are gone before the server answers; refused, they are back with the reason', async ({ page, request }) => {
  test.setTimeout(90_000);  // the server is made to take three seconds, several times
  await page.goto('/#tab=gallery');
  const cards = page.locator('[data-gallery] [data-i]');
  await cards.first().click({ button: 'right' });
  await page.getByRole('menu').getByText('New task...').click();
  await page.getByRole('dialog').getByRole('button', { name: /^Queue \d+ jobs/ }).click();
  await expect(page.getByText(/jobs queued/)).toBeVisible();
  await page.getByRole('dialog').getByRole('button', { name: 'Close' }).click();
  await page.getByRole('tab', { name: /^Queue/ }).click();
  const rows = page.locator('tr[data-job]');
  await expect(rows.nth(3)).toBeVisible();
  // the server takes its time: the page does not wait for it
  let slow = 3000, fail = false, refuse = () => {}, refused = Promise.resolve();
  const failing = () => { fail = true; refused = new Promise<void>(r => { refuse = r; }); };  // refused when the test says so, not after a time it may be late for
  const held = async (route: import('@playwright/test').Route) => {
    if (fail) await refused;
    else await new Promise(r => setTimeout(r, slow));
    if (fail) await route.fulfill({ status: 500, contentType: 'application/json', body: JSON.stringify({ detail: 'The disk is full.' }) });
    else await route.continue();
  };
  await page.route('**/api/queue/cancel', held);
  await page.route('**/api/queue/move', held);
  await page.route('**/api/queue/paused', held);
  await page.route('**/api/images/delete', held);
  await page.route('**/api/images/rate', held);
  const n = await rows.count(), last = await rows.nth(n - 1).getAttribute('data-job');
  // pause: the button is the other one at once
  await page.getByRole('button', { name: 'Pause', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Resume' })).toBeVisible({ timeout: 800 });
  // a job moved to the top is there at once
  await rows.nth(n - 1).click();
  await page.getByRole('toolbar', { name: 'Selection' }).getByRole('button', { name: 'Top' }).click();
  await expect(rows.first()).toHaveAttribute('data-job', last!, { timeout: 800 });
  // a job cancelled is gone at once, and stays gone while the queue is read again and again
  await rows.nth(2).click();
  await page.keyboard.press('Delete');
  await page.getByRole('dialog', { name: 'Cancel 1 job?' }).getByRole('button', { name: 'Cancel 1 job' }).click();
  await expect(rows).toHaveCount(n - 1, { timeout: 800 });
  await page.waitForTimeout(2500);  // the queue is read every two seconds meanwhile
  await expect(rows).toHaveCount(n - 1);
  await expect(page.getByText('1 job cancelled.')).toBeVisible();
  // refused: the job is back, and the reason is said
  failing();
  await rows.nth(1).click();
  await page.keyboard.press('Delete');
  await page.getByRole('dialog', { name: 'Cancel 1 job?' }).getByRole('button', { name: 'Cancel 1 job' }).click();
  await expect(rows).toHaveCount(n - 2, { timeout: 800 });
  refuse();
  await expect(page.getByText('The disk is full.')).toBeVisible();
  await expect(rows).toHaveCount(n - 1);
  fail = false; slow = 3000;
  // the queue as the next test expects it: running, with nothing waiting
  await page.unroute('**/api/queue/cancel'); await page.unroute('**/api/queue/paused');
  const left = await (await request.get('/api/queue/ids')).json();
  await request.post('/api/queue/cancel', { data: { ids: left.ids } });
  await request.put('/api/queue/paused', { data: { paused: false } });
  // the gallery: stars show at once; a deleted image is gone at once
  await page.getByRole('tab', { name: /^Gallery/ }).click();
  const made = page.locator('[data-gallery] [data-i]:not([data-making])');  // (the queue's jobs have cards too: not those)
  await expect(made.first()).toBeVisible();
  const total = await made.count(), first = await made.first().locator('img').getAttribute('src');
  await pick(made.nth(1));
  await page.keyboard.press('4');
  await expect(made.nth(1)).toContainText('★★★★', { timeout: 800 });
  // attributes: the window closes at once, and the side panel shows the value before the server has answered. The
  // server takes 8 seconds here: the panel opening asks the server for the picture's details (not held), which on a
  // busy machine takes a few seconds by itself
  slow = 8000;
  await page.route('**/api/attributes/*/values', held);
  await made.nth(1).click({ button: 'right' });
  await menu(page).getByText('Attributes...').click();
  const win = page.getByRole('dialog', { name: 'Attributes' });
  await win.getByRole('button', { name: 'Override' }).first().click();
  await win.getByLabel('Collection').fill('at-once');
  await win.getByRole('button', { name: 'Save' }).click();
  await expect(win).toBeHidden({ timeout: 800 });
  await details(made.nth(1));
  await expect(page.getByRole('complementary', { name: 'Details' }).getByText('at-once')).toBeVisible({ timeout: 5000 });
  await page.keyboard.press('Escape');
  await expect(page.getByText('Saved')).toBeVisible({ timeout: 12_000 });
  slow = 3000;
  // the override given up: opened again before the server has answered, the window already shows the prompt's value
  await expect(page.getByText('Saved')).toHaveCount(0, { timeout: 8000 });
  await made.nth(1).click({ button: 'right' });
  await menu(page).getByText('Attributes...').click();
  await expect(win.locator('[data-tone="warn"]', { hasText: 'Override' })).toBeVisible();
  await win.getByRole('button', { name: 'Use prompt value' }).click();
  await win.getByRole('button', { name: 'Save' }).click();
  await expect(win).toBeHidden({ timeout: 800 });
  await made.nth(1).click({ button: 'right' });
  await menu(page).getByText('Attributes...').click();
  await expect(win.locator('[data-tone="warn"]', { hasText: 'Override' })).toHaveCount(0, { timeout: 1500 });
  await expect(win.getByLabel('Collection')).not.toHaveValue('at-once');
  await page.keyboard.press('Escape');
  await expect(page.getByText('Saved')).toBeVisible({ timeout: 6000 });
  await page.keyboard.press('Escape');  // nothing selected
  await pick(made.first());
  await page.keyboard.press('Delete');
  await page.getByRole('dialog', { name: 'Move 1 image to the trash?' }).getByRole('button', { name: 'Move to trash' }).click();
  await expect(made.first().locator('img')).not.toHaveAttribute('src', first!, { timeout: 800 });
  await expect(page.getByText('1 image moved to the trash.')).toBeVisible({ timeout: 6000 });
  await expect.poll(() => made.count()).toBe(total - 1);
  failing();
  const next = await made.first().locator('img').getAttribute('src');
  await page.keyboard.press('Escape');  // nothing selected
  await pick(made.first());
  await page.keyboard.press('Delete');
  await page.getByRole('dialog', { name: 'Move 1 image to the trash?' }).getByRole('button', { name: 'Move to trash' }).click();
  await expect(made.first().locator('img')).not.toHaveAttribute('src', next!, { timeout: 500 });
  refuse();
  await expect(page.getByText('The disk is full.')).toBeVisible();
  await expect(made.first().locator('img')).toHaveAttribute('src', next!);
  await request.post('/api/images/restore', { data: { all: true } });  // the library as it was
});

test('Delete is offered under Move to trash when a key is held: the image is deleted, not kept in the trash', async ({ page, request }) => {
  await page.goto('/#tab=gallery');
  const inTrash = (await (await request.get('/api/images', { params: { meta: 'trash' } })).json()).total;
  const made = page.locator('[data-gallery] [data-i]:not([data-making])');
  // three images made for this test (the newest are first): the library is as it was once they are deleted
  await expect(made.first()).toBeVisible();
  const before = await made.count();
  const it = (await (await request.get('/api/images', { params: { limit: 1, meta: 'with' } })).json()).items[0];
  await request.post('/api/test/engine?paused=false&seconds=0.1');
  await request.post('/api/gen/submit', { data: { image_id: it.id, seed_mode: 'list', seed_spec: '555001-555003' } });
  await expect(made).toHaveCount(before + 3, { timeout: 30_000 });
  const n = await made.count();
  await made.first().click({ button: 'right' });
  await expect(menu(page).getByText('Move to trash...')).toBeVisible();
  await expect(menu(page).getByText('Delete...', { exact: true })).toHaveCount(0);  // not without the key
  await page.keyboard.press('Escape');
  await made.first().click({ button: 'right', modifiers: ['Alt'] });
  await expect(menu(page).getByText('Move to trash...')).toBeVisible();
  await menu(page).getByText('Delete...', { exact: true }).click();
  await page.getByRole('dialog', { name: 'Delete 1 image?' }).getByRole('button', { name: 'Delete' }).click();
  await expect(page.getByText('1 image deleted.')).toBeVisible();
  await expect(made).toHaveCount(n - 1);
  // Shift+Delete: the same, from the keyboard
  await page.keyboard.press('Escape');  // nothing selected
  await pick(made.first());
  await page.keyboard.press('Shift+Delete');
  await page.getByRole('dialog', { name: 'Delete 1 image?' }).getByRole('button', { name: 'Delete' }).click();
  await expect(made).toHaveCount(n - 2);
  expect((await (await request.get('/api/images', { params: { meta: 'trash' } })).json()).total).toBe(inTrash);  // none of them is kept there
  // Shift held while Move to trash is chosen: the same, as in a file manager
  await made.first().click({ button: 'right' });
  await menu(page).getByText('Move to trash...').click({ modifiers: ['Shift'] });
  await page.getByRole('dialog', { name: 'Delete 1 image?' }).getByRole('button', { name: 'Delete' }).click();
  await expect(made).toHaveCount(before);
});

test('a machine with two cards running short jobs: a bar per card, and the waiting list never moves as the cards go between jobs', async ({ page, request }) => {
  test.setTimeout(90_000);
  await request.post('/api/test/engines?n=2&seconds=1');
  await request.post('/api/test/engine?paused=false&seconds=1');
  try {
    const it = (await (await request.get('/api/images', { params: { limit: 1, meta: 'with' } })).json()).items[0];
    await request.put('/api/queue/paused', { data: { paused: true } });
    await request.post('/api/gen/submit', { data: { image_id: it.id, seed_mode: 'list', seed_spec: '771001-771030' } });
    await request.put('/api/queue/paused', { data: { paused: false } });
    await page.goto('/#tab=queue');
    await expect(page.locator('[data-run]')).toHaveCount(2, { timeout: 15_000 });
    const tops = new Set<number>(), counts = new Set<number>();
    for (let i = 0; i < 120; i++) {  // about ten seconds: each card ends and starts a job several times
      const [top, n, waiting] = await page.evaluate(() => [Math.round(document.querySelector('tr[data-job]')?.getBoundingClientRect().top ?? -1),
        document.querySelectorAll('[data-run]').length, document.querySelectorAll('tr[data-job]').length]);
      if (waiting > 2) { tops.add(top); counts.add(n); }
      await page.waitForTimeout(80);
    }
    expect([...counts]).toEqual([2]);  // a bar per card all along: a card between two jobs keeps its bar
    expect([...tops]).toHaveLength(1);
  } finally {
    await request.post('/api/queue/clear');
    await request.post('/api/test/engines?n=1');
  }
});

test('a machine with two cards: two jobs run at once, each shown with its card; Stop puts both back in order', async ({ page, request }) => {
  test.setTimeout(60_000);
  await request.post('/api/test/engines?n=2&seconds=20');
  await request.post('/api/test/engine?paused=false&seconds=20');
  try {
    const it = (await (await request.get('/api/images', { params: { limit: 1, meta: 'with' } })).json()).items[0];
    await request.put('/api/queue/paused', { data: { paused: true } });
    const sent = await (await request.post('/api/gen/submit', { data: { image_id: it.id, seed_mode: 'list', seed_spec: '661001-661003' } })).json();
    await request.put('/api/queue/paused', { data: { paused: false } });
    await page.goto('/#tab=queue');
    const runs = page.locator('[data-run]');
    await expect(runs).toHaveCount(2, { timeout: 15_000 });  // one on each card, the third waits
    await expect(runs.nth(0).getByText(/^Card [AB]$/)).toBeVisible();
    await expect(runs.nth(1).getByText(/^Card [AB]$/)).toBeVisible();
    expect(new Set(await runs.locator('[data-card]').allTextContents()).size).toBe(2);
    await expect(page.locator('tr[data-job]')).toHaveCount(1);
    // the strip says what each card is doing; Run on keeps the waiting job for one card
    const strip = page.getByRole('list', { name: 'Cards' });
    await expect(strip.getByRole('listitem')).toHaveText([/Card A\s*Running/, /Card B\s*Running/]);
    const tall = (await strip.boundingBox())!.height;  // one line, whatever it says and however narrow the window: the queue under it never moves
    await page.setViewportSize({ width: 640, height: 900 });
    expect((await strip.boundingBox())!.height).toBe(tall);
    await page.setViewportSize({ width: 1280, height: 720 });
    await page.locator('tr[data-job]').first().click({ button: 'right' });
    await menu(page).getByText('Run on').hover();
    await menu(page).getByText('Card B', { exact: true }).click();
    await expect(page.locator('tr[data-job]').first().getByText('Card B')).toBeVisible();
    expect((await (await request.get('/api/queue')).json()).pending[0].pin).toBe('gpu1');
    await page.locator('tr[data-job]').first().click({ button: 'right' });
    await menu(page).getByText('Run on').hover();
    await menu(page).getByText('Any card').click();
    await expect(page.locator('tr[data-job]').first().getByText('Card B')).toHaveCount(0);
    const status = await (await request.get('/api/comfy/status')).json();
    expect(status.running).toBe(2);
    expect(status.running_ids.sort()).toEqual(sent.prompt_ids.slice(0, 2).sort());
    // the live preview shows one of them and turns to the other
    const live = page.getByLabel('Live preview');
    await expect(live.getByText('1 of 2')).toBeVisible();
    await live.getByRole('button', { name: 'Next job' }).click();
    await expect(live.getByText('2 of 2')).toBeVisible();
    await live.getByRole('button', { name: 'Previous job' }).click();
    await expect(live.getByText('1 of 2')).toBeVisible();
    await page.getByRole('tab', { name: /^Gallery/ }).click();  // both are in the gallery as images being made
    await page.getByRole('complementary').first().getByRole('button', { name: /^Queued/ }).click();
    await expect(page.locator('[data-making]:not([data-queued])')).toHaveCount(2);
    await page.getByRole('tab', { name: /^Queue/ }).click();
    await page.getByRole('button', { name: 'Stop', exact: true }).click();
    await expect(runs).toHaveCount(0);
    await expect(strip.getByRole('listitem')).toHaveText([/Card A\s*Idle/, /Card B\s*Idle/]);
    expect((await strip.boundingBox())!.height).toBe(tall);  // between jobs: the same
    await expect(page.locator('tr[data-job]')).toHaveCount(3);
    const q = await (await request.get('/api/queue/ids')).json();
    expect(q.ids).toEqual(sent.prompt_ids);  // the two that ran are first again, as they were
    await request.post('/api/queue/cancel', { data: { ids: q.ids } });
    // one card stopped: the queue gives it nothing, and the other card takes the jobs; started, it is idle again
    await expect(strip.getByRole('listitem')).toHaveText([/Card A\s*Idle/, /Card B\s*Idle/]);
    await strip.getByRole('button', { name: 'Stop Card B' }).click();
    await expect(strip.getByRole('listitem').nth(1)).toHaveText(/Card B\s*Stopped/);
    await request.put('/api/queue/paused', { data: { paused: false } });
    const more = await (await request.post('/api/gen/submit', { data: { image_id: it.id, seed_mode: 'list', seed_spec: '661011-661012' } })).json();
    await expect(runs).toHaveCount(1, { timeout: 15_000 });
    await expect(runs.first().locator('[data-card]')).toHaveText('Card A');
    await expect(page.locator('tr[data-job]')).toHaveCount(1);  // the second waits: it is not given to the stopped card
    await strip.getByRole('button', { name: 'Start Card B' }).click();
    await expect(runs).toHaveCount(2, { timeout: 15_000 });
    await request.put('/api/queue/paused', { data: { paused: true } });
    await request.post('/api/queue/stop');
    await request.post('/api/queue/cancel', { data: { ids: more.prompt_ids } });
    // the Manager: each card with its engine, and the choice of the cards that have one
    await page.goto('/#tab=tools&tool=comfyui');
    const table = page.locator('[data-cards]');
    await expect(table.getByRole('row')).toHaveCount(2);
    await expect(table.getByRole('button', { name: 'Log' })).toHaveCount(2);
    await table.getByLabel('Use Card B').uncheck();
    await page.getByRole('button', { name: 'Use these cards' }).click();
    await expect(page.getByRole('dialog').getByText('ComfyShelf restarts with Card A.')).toBeVisible();
    await page.getByRole('dialog').getByRole('button', { name: 'Change' }).click();
    await expect(table.getByRole('row').nth(1).getByText('Not used')).toBeVisible();
  } finally {
    await request.put('/api/queue/paused', { data: { paused: false } });
    await request.post('/api/test/engines?n=1');
  }
});

test('a pinned stack closes when one image of it is left; an image sent to the trash while trashed images are listed still counts', async ({ page, request }) => {
  test.setTimeout(60_000);
  const side = page.getByRole('complementary').first();
  await page.getByRole('button', { name: 'Stack by' }).click();  // Stack by
  await page.getByRole('menuitemcheckbox', { name: 'CFG' }).click();
  await page.keyboard.press('Escape');
  await page.mouse.move(2, 2);
  const stacks = page.locator('button[title*=" variations: "]'), panel = page.locator('[data-stack-panel]');
  const trash = async () => {
    await page.keyboard.press('Delete');
    await page.getByRole('dialog').getByRole('button', { name: 'Move to trash' }).click();
  };
  try {
    // trashed images listed: the stack keeps every card, so it stays a stack however many are in the trash
    await side.getByRole('button', { name: /^Trashed/ }).click();
    await expect(stacks.first()).toBeVisible();
    await stacks.first().click();
    await expect(panel).toHaveAttribute('data-pinned', /./);
    const n = await panel.locator('[data-i]').count();
    expect(n).toBeGreaterThan(1);
    for (let i = 0; i < n - 1; i++) {
      await pick(panel.locator('[data-i]:not([data-trashed])').first());
      await trash();
      await expect(panel.locator('[data-trashed]')).toHaveCount(i + 1);
    }
    await expect(panel.locator('[data-i]')).toHaveCount(n);
    await expect(panel).toHaveAttribute('data-pinned', /./);  // one image not in the trash, and still a stack: its cards are all here
    await page.keyboard.press('Escape');
    await request.post('/api/images/restore', { data: { all: true } });
    await side.getByRole('button', { name: /^Trashed/ }).click();
    // trashed images not listed: each one sent to the trash leaves; with one left it is no longer a stack
    await expect(page.locator('[data-trashed]')).toHaveCount(0);
    await stacks.first().click();
    await expect(panel).toHaveAttribute('data-pinned', /./);
    const m = await panel.locator('[data-i]').count();
    for (let left = m; left > 1; left--) {
      await expect(panel.locator('[data-i]')).toHaveCount(left);
      await pick(panel.locator('[data-i]').first());
      await trash();
    }
    await expect(panel).toHaveCount(0);  // closed by itself: the image left is a card of the gallery again
  } finally {
    await request.post('/api/images/restore', { data: { all: true } });
  }
});

test('Queue in New task: working looks unlike nothing to do, and once queued it stays done until the form changes', async ({ page, request }) => {
  await cards(page).first().click();
  await page.keyboard.press(' ');
  const win = page.getByRole('dialog', { name: 'New task' });
  await win.getByRole('textbox', { name: 'CFG' }).fill('3.3');  // something new to queue
  const main = win.locator('button[data-autofocus]');
  await expect(main).toHaveText(/Queue 1 job/);
  // the server takes its time, to queue and to say what is new afterwards
  await page.route('**/api/gen/submit', async r => { await new Promise(x => setTimeout(x, 1500)); await r.continue(); });
  await page.route('**/api/gen/plan', async r => { await new Promise(x => setTimeout(x, 1200)); await r.continue(); });
  // every state the button goes through from the press on, sampled in the page
  await page.evaluate(() => {
    const b = document.querySelector<HTMLButtonElement>('[role="dialog"] button[data-autofocus]')!, w = window as unknown as { __seen: string[] };
    w.__seen = [];
    const note = () => { const s = b.hasAttribute('data-loading') ? 'working' : b.disabled ? 'done' : 'ready'; if (w.__seen.at(-1) !== s) w.__seen.push(s); };
    new MutationObserver(note).observe(b, { attributes: true, childList: true, subtree: true, characterData: true });
  });
  await main.click();
  await expect(main).toHaveAttribute('data-loading', /./);  // working: a spinner, not the look of nothing to do
  await expect(main).not.toHaveAttribute('data-disabled', /./);  // (not pressable meanwhile, but not drawn as disabled)
  await expect(page.getByText('1 job queued')).toBeVisible();
  await expect(main).toBeDisabled();
  await expect(main).toHaveText('Nothing new');
  await page.waitForTimeout(2000);  // while what is new is worked out again, and after
  expect(await page.evaluate(() => (window as unknown as { __seen: string[] }).__seen)).toEqual(['working', 'done']);  // never ready in between
  await win.getByRole('textbox', { name: 'CFG' }).fill('3.4');  // the form changed: something to queue again
  await expect(main).toBeEnabled({ timeout: 6000 });
  await expect(main).toHaveText(/Queue 1 job/);
  const q = await (await request.get('/api/queue/ids')).json();
  await request.post('/api/queue/cancel', { data: { ids: q.ids } });
});

test('an enhanced image is described as its original, and stacks with it by Enhanced', async ({ page, request }) => {
  test.setTimeout(60_000);
  const it = (await (await request.get('/api/images', { params: { limit: 1, meta: 'with' } })).json()).items[0];
  await request.put('/api/queue/paused', { data: { paused: false } });
  await request.post('/api/test/engine?paused=false&seconds=0.2');
  const sent = await (await request.post('/api/enhance', { data: { image_ids: [it.id], kind: 'textures', seed: it.seed + 1, keep_original: true } })).json();  // another seed for the pass
  expect(sent.sent).toBe(1);
  const same = async () => ((await (await request.get('/api/images', { params: { limit: 200, meta: 'with', prompt: [it.prompt_hash] } })).json()).items as
    { id: number; seed: number; steps: number; cfg: number; sampler: string; attrs: Record<string, { value: unknown }> }[]).filter(x => x.attrs.enhanced?.value === 'textures');
  await expect.poll(async () => (await same()).length, { timeout: 30_000 }).toBe(1);
  const made = (await same())[0];
  expect([made.seed, made.steps, made.cfg, made.sampler]).toEqual([it.seed, it.steps, it.cfg, it.sampler]);  // the original's, not the pass's
  await page.goto('/#tab=gallery');
  // The filter starts with the images not enhanced: picking it leaves the enhanced ones out, and is found by typing
  const ids = async (enhanced: string) => ((await (await request.get('/api/images', { params: { limit: 500, enhanced: [enhanced] } })).json()).items as { id: number }[]).map(x => x.id);
  const none = await ids('(none)'), any = await ids('(any)');
  expect(any).toContain(made.id);
  expect(none).not.toContain(made.id);
  const search = page.getByLabel('Search enhanced');
  await search.click();
  await expect(page.getByRole('option').first()).toHaveText(/^not enhanced/);
  const listed = page.waitForResponse(r => r.url().includes('/api/images?') && decodeURIComponent(r.url()).includes('enhanced=(none)') && r.ok());
  await search.fill('not enh');
  await page.keyboard.press('Enter');
  await expect(page.getByRole('button', { name: 'Remove not enhanced' })).toBeVisible();
  await listed;
  await page.getByRole('button', { name: 'Remove not enhanced' }).click();
  // Stack by Enhanced: the original and its enhanced version fold into one card
  await page.getByRole('button', { name: 'Stack by' }).click();
  await page.getByRole('menuitemcheckbox', { name: 'Enhanced' }).click();
  await page.keyboard.press('Escape');
  await page.mouse.move(2, 2);
  // the original (none) and this enhanced version (textures) in one card: with others, when earlier tests left any
  const stack = page.locator('button[title*=" variations: "][title*="none"][title*="textures"]');
  await expect(stack).toHaveCount(1);
  await stack.click();
  const panel = page.locator('[data-stack-panel]');
  await expect.poll(() => panel.locator('[data-i]').count()).toBeGreaterThanOrEqual(2);
});

test("an enhanced image's original leaves the gallery and is its first artifact; its menu restores it, or deletes it for good", async ({ page, request }) => {
  test.setTimeout(90_000);
  const all = async () => { const q = await (await request.get('/api/queue')).json(); return [...q.running.map((j: { id: string }) => j.id), ...(await (await request.get('/api/queue/ids')).json()).ids]; };
  await request.post('/api/queue/cancel', { data: { ids: await all() } });
  await request.put('/api/queue/paused', { data: { paused: false } });
  await request.post('/api/test/engine?paused=false&seconds=0.2');
  const total = async () => (await (await request.get('/api/images?limit=1')).json()).total as number, before = await total();
  const it = (await (await request.get('/api/images', { params: { limit: 1, meta: 'with' } })).json()).items[0];
  try {  // an image of this test's own first (the demo images stay as they are), then it enhanced
    await request.post('/api/gen/submit', { data: { image_id: it.id, seed_mode: 'list', seed_spec: '515001' } });
    await expect.poll(total, { timeout: 30_000 }).toBe(before + 1);
    const original = (await (await request.get('/api/images', { params: { limit: 1, meta: 'with' } })).json()).items[0];
    expect(original.seed).toBe(515001);
    await expect.poll(async () => (await (await request.get(`/api/images/${original.id}`)).json()).making ?? null, { timeout: 15_000 }).toBeNull();  // made: the image itself
    // the side panel open on it while it is enhanced: the panel moves to the enhanced image when it arrives
    await page.goto('/#tab=gallery');
    await details(cards(page).first());
    const panel = page.getByRole('complementary', { name: 'Details' });
    await expect(panel.locator('[data-artifact]')).toHaveCount(0);  // no earlier version yet
    const sent = await (await request.post('/api/enhance', { data: { image_ids: [original.id], kind: 'textures', seed: 7 } })).json();
    expect(sent.sent, JSON.stringify(sent)).toBe(1);
    await expect.poll(async () => (await request.get(`/api/images/${original.id}`)).status(), { timeout: 30_000 }).toBe(404);  // out of the gallery
    expect(await total()).toBe(before + 1);  // the enhanced image in its place
    const made = (await (await request.get('/api/images', { params: { limit: 1, meta: 'with' } })).json()).items[0];
    const kept = await (await request.get(`/api/images/${made.id}/artifacts`)).json();
    expect(kept.map((a: { label: string; kind: string }) => [a.label, a.kind])).toEqual([['Before textures', 'original']]);  // what it was used for
    expect((await request.get(kept[0].file)).ok()).toBe(true);
    // the artifact's menu: from its ⋯ button, or a right click on it (the enhanced image's, in the panel that was open)
    const art = panel.locator(`[data-artifact="${kept[0].id}"]`);
    await art.getByRole('button', { name: 'Before textures: more' }).click();
    await expect(page.getByRole('menu').getByRole('menuitem')).toHaveText(['Compare with the image', 'Show details', 'Open in a new tab', 'Copy hash', 'Copy image', 'Restore', 'Delete']);
    await page.keyboard.press('Escape');
    await art.click({ button: 'right' });
    await page.getByRole('menuitem', { name: 'Restore' }).click();
    await expect(page.getByText('The earlier version is back in the gallery.')).toBeVisible();
    await expect.poll(total, { timeout: 15_000 }).toBe(before + 2);  // the original back, beside the enhanced one
    // enhanced again: its artifact deleted for good, after asking, and gone from the panel at once
    await request.post('/api/enhance', { data: { image_ids: [made.id], kind: 'textures', seed: 8 } });
    await expect.poll(async () => (await request.get(`/api/images/${made.id}`)).status(), { timeout: 30_000 }).toBe(404);
    const again = (await (await request.get('/api/images', { params: { limit: 1, meta: 'with' } })).json()).items[0];
    const its = await (await request.get(`/api/images/${again.id}/artifacts`)).json();
    await expect(cards(page).first().locator('img').first()).toHaveAttribute('src', again.thumb, { timeout: 15_000 });  // the gallery has it too
    await details(cards(page).first());
    await panel.locator(`[data-artifact="${its[0].id}"]`).click({ button: 'right' });
    await page.getByRole('menuitem', { name: 'Delete', exact: true }).click();
    await page.getByRole('dialog').getByRole('button', { name: 'Delete' }).click();
    await expect(panel.locator('[data-artifact]')).toHaveCount(0);
    expect(await (await request.get(`/api/images/${again.id}/artifacts`)).json()).toEqual([]);
    expect((await request.get(its[0].file)).status()).toBe(404);
  } finally {
    await request.post('/api/test/engine?paused=true');
    await request.post('/api/queue/cancel', { data: { ids: await all() } });
    await expect.poll(async () => { await request.post('/api/test/unmake'); return total(); }, { timeout: 15_000 }).toBe(before);
  }
});

test('Library > Models: root can delete a model file, after being told what goes', async ({ page }) => {
  await page.goto('/#tab=tools&tool=models');
  await page.getByRole('button', { name: /SDXL/ }).first().click();  // a family's files
  // a file's family: said how it was told; the families A to Z, Wan among them, Not a model last
  const fam = page.getByRole('combobox').filter({ hasText: /^$/ }).or(page.locator('input[value^="auto:"]')).first();
  await expect(fam).toHaveValue(/^auto: SDXL, from its (folder|name|images)$/);
  await fam.click();
  const names = await page.getByRole('option').allTextContents();
  expect(names.at(-1)).toBe('Not a model');
  expect(names).toContain('Wan');
  const fams = names.slice(0, -1).filter(n => !n.startsWith('auto'));
  expect(fams).toEqual([...fams].sort((a, b) => a.localeCompare(b, undefined, { sensitivity: 'base', numeric: true })));
  await page.keyboard.press('Escape');
  const del = page.getByRole('button', { name: 'Delete' }).first();
  await expect(del).toBeVisible();
  await del.click();
  const ask = page.getByRole('dialog');
  await expect(ask.getByText(/^The file is deleted from its model folder and cannot be restored\./)).toBeVisible();
  await ask.getByRole('button', { name: 'Cancel' }).click();
  await expect(ask).toHaveCount(0);
  // confirmed: the button is busy while the file is deleted (the answer held back here; no file is deleted)
  let answer!: () => void;
  await page.route('**/api/models/delete', route => new Promise<void>(r => { answer = () => { void route.fulfill({ json: { ok: true } }); r(); }; }));
  await del.click();
  await ask.getByRole('button', { name: 'Delete' }).click();
  await expect(del).toHaveAttribute('data-loading', 'true');
  answer();
  await expect(del).not.toHaveAttribute('data-loading', 'true');
});

test.describe(() => {
  test.use({ serviceWorkers: 'block' });  // the page's requests seen by the test, which slows some (not by the app's worker)
  test('the Matrix sorted Custom: rows and columns dragged into place, kept when another sort is picked and Custom again', async ({ page }) => {
    await page.setViewportSize({ width: 1500, height: 900 });
    await page.getByText('Matrix', { exact: true }).click();
    const table = page.locator('[data-gallery] table');
    await expect(table.locator('[data-i]').first()).toBeVisible();
    const sortBy = page.getByRole('button', { name: 'Sort by' });
    const pickSort = async (name: string) => {
      await sortBy.click();
      const item = menu(page).getByRole('menuitem', { name, exact: true }).first();
      // where it is not there: what the menu holds, or that it is not open
      await item.waitFor({ timeout: 10_000 }).catch(async () => {
        throw new Error(`No ${name} in the sort menu. Open menus: ${await menu(page).count()}; their items: ${JSON.stringify(await menu(page).getByRole('menuitem').allInnerTexts())}`);
      });
      await item.click();
      await expect(sortBy).toHaveText(name);
    };
    const rowNames = () => table.locator('tbody tr[data-flip]').evaluateAll(trs => trs.map(t => (t as HTMLElement).dataset.flip!).filter(v => !v.endsWith('\u0000name')));  // each row by its value: its text also holds counts that change as pictures arrive
    const colNames = () => table.locator('thead th').evaluateAll(ths => ths.slice(1).map(t => (t as HTMLElement).innerText.trim()));
    await pickSort('Custom');
    await expect(page.getByRole('button', { name: /^Sort direction/ })).toBeDisabled();  // an order of its own: no direction
    // the rows as the Custom order places them, not the previous sort's still on screen: the same for a whole second
    let seen = '';
    await expect.poll(async () => { const now = JSON.stringify([await rowNames(), await colNames()]), same = now === seen; seen = now; return same; },
      { intervals: [1000], timeout: 20_000 }).toBe(true);
    const rows0 = await rowNames(), cols0 = await colNames();
    expect(rows0.length).toBeGreaterThan(1);
    // a row's name: each part on a line of its own, never wrapped
    await expect(table.locator('tbody th').first()).toHaveCSS('white-space', 'nowrap');
    // from here the pages of a custom order come slowly, the others at once: the page shows the order as moved
    // without waiting for the server, whatever page it answered with last
    const slow = async (r: import("@playwright/test").Route) => { await new Promise(f => setTimeout(f, 10_000)); await r.continue().catch(() => {}); };
    await page.route(/\/api\/images\?.*custom=/, slow);
    // the first row one place down, with its handle and the keys (a drag does the same)
    // focused and pressed in one step: a row drawn again as its pictures arrive would lose a focus given before
    await table.locator('tbody th').first().getByRole('button', { name: /^Move / }).press('ArrowDown');
    const rows1 = [rows0[1], rows0[0], ...rows0.slice(2)];
    await expect.poll(rowNames).toEqual(rows1);
    if (cols0.length > 1) {
      await table.locator('thead th').nth(1).getByRole('button', { name: /^Move / }).press('ArrowRight');
      await expect.poll(colNames).toEqual([cols0[1], cols0[0], ...cols0.slice(2)]);
    }
    // another sort, then Custom again: as it was left, shown at once, before the server has answered the move
    await pickSort('Generated');
    await expect(table.locator('tbody th').first().getByRole('button', { name: /^Move / })).toHaveCount(0);
    await pickSort('Custom');
    await expect.poll(rowNames, { timeout: 2000 }).toEqual(rows1);
    await page.unroute(/\/api\/images\?.*custom=/, slow);
    await expect.poll(rowNames, { timeout: 15_000 }).toEqual(rows1);  // and once the server has answered
    if (cols0.length > 1) await expect.poll(colNames).toEqual([cols0[1], cols0[0], ...cols0.slice(2)]);
    await page.reload();  // kept on this device
    await expect.poll(rowNames).toEqual(rows1);
    await pickSort('Generated');
  });
});

test('the Sort menu opened before what it lists is read fills in once it is', async ({ browser }) => {
  const ctx = await browser.newContext({ serviceWorkers: 'block' }), page = await ctx.newPage();
  let go!: () => void;
  const held = new Promise<void>(r => { go = r; });
  await page.route(/\/api\/attributes$/, async r => { await held; await r.continue(); });
  await page.goto('/#tab=gallery');
  await page.getByRole('button', { name: 'Sort by' }).click();
  await expect(menu(page)).toContainText('Reading');
  go();
  await expect(menu(page).getByRole('menuitem', { name: 'Dimensions', exact: true })).toBeVisible();
  await ctx.close();
});

test('a row dragged past the bottom of the gallery scrolls it, and goes in a row that was out of view', async ({ page }) => {
  await page.setViewportSize({ width: 1200, height: 520 });
  await page.getByText('Matrix', { exact: true }).click();
  const table = page.locator('[data-gallery] table'), view = page.locator('[data-scroll]').first();
  await expect(table.locator('[data-i]').first()).toBeVisible();
  const sortBy = page.getByRole('button', { name: 'Sort by' });
  await sortBy.click(); await menu(page).getByRole('menuitem', { name: 'Custom', exact: true }).first().click();
  const rowNames = () => table.locator('tbody tr[data-flip]').evaluateAll(trs => trs.map(t => (t as HTMLElement).dataset.flip!).filter(v => !v.endsWith('\u0000name')));  // each row by its value: its text also holds counts that change as pictures arrive
  const rows0 = await rowNames(), last = table.locator('tbody th').last();
  expect(await view.evaluate(el => el.scrollHeight > el.clientHeight + 100)).toBe(true);  // the last row out of view
  await expect(last).not.toBeInViewport();
  const start = table.locator('tbody th').first().getByRole('button', { name: /^Move / });
  await start.hover();  // once the rows have settled (the images still arriving move them)
  const grip = (await start.boundingBox())!, box = (await view.boundingBox())!;
  await page.mouse.down();
  await expect(table.locator('tbody tr[data-sorting]')).toHaveCount(1);  // the drag is under way
  await page.mouse.move(grip.x + grip.width / 2, box.y + box.height + 30, { steps: 4 });  // past the bottom, held there
  await expect.poll(() => view.evaluate(el => el.scrollTop + el.clientHeight >= el.scrollHeight - 1), { timeout: 10_000 }).toBe(true);
  const lastRow = await settledBox(table.locator('tbody tr').last());  // where the last row is, once scrolled into view
  await page.mouse.move(grip.x + grip.width / 2, lastRow.y + lastRow.height * 0.75, { steps: 3 });  // on the last row, below its middle
  await page.mouse.up();
  await expect.poll(rowNames).toEqual([...rows0.slice(1), rows0[0]]);
  // and back up: held on the toolbar above the rows, the gallery scrolls up to the first
  // the moved row arrived: it slides from where it was, and a box read before the slide starts is where it was
  await expect.poll(() => table.locator('tbody tr').last().evaluate(tr => tr.getAnimations({ subtree: true }).length + (getComputedStyle(tr).transform !== 'none' ? 1 : 0))).toBe(0);
  await table.locator('tbody tr').last().evaluate(tr => { const v = tr.closest('[data-scroll]')!; v.scrollTop += tr.getBoundingClientRect().top - v.getBoundingClientRect().top - 220; });
  expect(await view.evaluate(el => el.scrollTop)).toBeGreaterThan(200);  // the first row's top out of view
  const handle = last.getByRole('button', { name: /^Move / });
  await handle.hover();  // once the rows have settled
  const back = (await handle.boundingBox())!;
  await page.mouse.down();
  await page.mouse.move(back.x + back.width / 2, box.y + 40, { steps: 4 });
  await expect.poll(() => view.evaluate(el => el.scrollTop), { timeout: 10_000 }).toBe(0);
  const first = (await table.locator('tbody tr').first().boundingBox())!;
  await page.mouse.move(back.x + back.width / 2, first.y + 20, { steps: 3 });
  await page.mouse.up();
  await expect.poll(rowNames).toEqual(rows0);
  await sortBy.click(); await menu(page).getByRole('menuitem', { name: 'Generated', exact: true }).first().click();
});

test('the Matrix scrolled sideways: row names stay in view, then fold to a strip with each field, whole on hover', async ({ page }) => {
  await page.setViewportSize({ width: 1000, height: 700 });
  await page.evaluate(() => { const k = Object.keys(localStorage).find(k => /^comfyshelf(:|$)/.test(k))!; const s = JSON.parse(localStorage[k]); Object.assign(s.state, { x: ['prompt', 'model'], y: ['steps'], axes: {}, mode: 'compare', thumb: 300, focus: { gallery: '', compare: '' } }); localStorage[k] = JSON.stringify(s); });
  await page.reload();
  const table = page.locator('[data-gallery] table'), view = page.locator('[data-scroll]').first(), name = table.locator('tbody th').first();
  await expect(table.locator('[data-i]').first()).toBeVisible();
  expect(await name.locator('[class*=rname]').evaluate(el => (el as HTMLElement).innerText)).toMatch(/^#[0-9a-f]{8}\n\S/);  // the hash, then the model on a line of its own
  expect(await name.locator('[class*=rname] > span').evaluate(el => getComputedStyle(el).writingMode)).toBe('horizontal-tb');  // read across; only the folded strip reads upwards
  const edge = async () => (await view.boundingBox())!.x;
  await view.evaluate(el => { el.scrollLeft = 60; });
  await expect(table).not.toHaveAttribute('data-folded', /./);
  expect(Math.round((await name.boundingBox())!.x)).toBe(Math.round(await edge()));  // pinned at the edge, whole
  await view.evaluate(el => { el.scrollLeft = el.scrollWidth; });
  await expect(table).toHaveAttribute('data-folded', /./);  // the first column of images reached the strip: folded
  const strip = name.locator('[class*=strip] > span');
  await expect(strip.locator('[class*=upward] > span')).toHaveText([/^#[0-9a-f]{8}$/, /\S/]);  // each field a line: the prompt by its hash, the model
  await expect(strip.getByRole('button', { name: /^Move / })).toHaveCount(0);  // the grip only with the Custom sort
  await strip.locator('[class*=upward]').hover();
  await expect(page.getByRole('tooltip')).toContainText(/#[0-9a-f]{8}/);
  // sorted Custom: the strip has the grip too, and the rows move by it
  const sortBy = page.getByRole('button', { name: 'Sort by' });
  await sortBy.click(); await menu(page).getByRole('menuitem', { name: 'Custom', exact: true }).first().click();
  await view.evaluate(el => { el.scrollLeft = el.scrollWidth; });
  await expect(table).toHaveAttribute('data-folded', /./);
  const names = () => table.locator('tbody tr[data-sort-id]').evaluateAll(trs => trs.map(t => t.getAttribute('data-sort-id')));
  const before = await names();
  expect(before.length).toBeGreaterThan(1);
  await strip.getByRole('button', { name: /^Move / }).focus();
  await page.keyboard.press('ArrowDown');
  await expect.poll(names).toEqual([before[1], before[0], ...before.slice(2)]);
  await sortBy.click(); await menu(page).getByRole('menuitem', { name: 'Generated', exact: true }).first().click();
  await view.evaluate(el => { el.scrollLeft = 0; });
  await expect(table).not.toHaveAttribute('data-folded', /./);  // back: the names again
  await page.evaluate(() => { const k = Object.keys(localStorage).find(k => /^comfyshelf(:|$)/.test(k))!; const s = JSON.parse(localStorage[k]); Object.assign(s.state, { x: ['model'], y: ['seed'], mode: 'gallery', thumb: 200 }); localStorage[k] = JSON.stringify(s); });
});

test("an image's artifacts: what its job kept on the way, in the side panel, each compared with the image", async ({ page, request }) => {
  const all = async () => { const q = await (await request.get('/api/queue')).json(); return [...q.running.map((j: { id: string }) => j.id), ...(await (await request.get('/api/queue/ids')).json()).ids]; };
  await request.post('/api/queue/cancel', { data: { ids: await all() } });
  await request.put('/api/queue/paused', { data: { paused: false } });
  await request.post('/api/test/engine?paused=false&seconds=0.2');
  const it = (await (await request.get('/api/images', { params: { limit: 1 } })).json()).items[0];
  const graph = await (await request.get(`/api/images/${it.id}/graph`)).json();
  const decode = Object.keys(graph).find(k => graph[k].class_type === 'VAEDecode')!;
  const sampler = Object.keys(graph).find(k => /KSampler/.test(graph[k].class_type))!;
  graph[sampler].inputs.seed = 4242001;  // a new picture, not the image itself again
  graph['900'] = { class_type: 'ShelfArtifact', inputs: { images: [decode, 0], label: 'Before hires pass', filename_prefix: 'x' } };
  const workflow = await (await request.post('/api/canvas/open', { data: { data: graph } })).json();
  const total = async () => (await (await request.get('/api/images?limit=1')).json()).total as number, before = await total();
  expect((await request.post('/api/canvas/run', { data: { workflow } })).ok()).toBe(true);
  try {
    await expect.poll(total, { timeout: 30_000 }).toBe(before + 1);  // one image in the gallery: the kept picture is not one
    const made = (await (await request.get('/api/images', { params: { limit: 1 } })).json()).items[0];
    await expect.poll(async () => (await (await request.get(`/api/images/${made.id}`)).json()).artifacts, { timeout: 15_000 }).toBe(1);
    await page.reload();
    await details(cards(page).first());
    const panel = page.getByRole('complementary', { name: 'Details' });
    const kept = panel.getByRole('button', { name: 'Before hires pass', exact: true });
    await expect(kept.locator('img')).toHaveAttribute('src', /\/api\/artifacts\/\d+\/thumb/);
    await kept.click();
    const compare = page.getByRole('dialog', { name: 'Compare' });
    await expect(compare.locator('img').first()).toBeVisible();
    await expect(compare.locator('img[src*="/api/artifacts/"]').first()).toBeAttached();  // the artifact, beside the image
    await page.keyboard.press('Escape');
    await expect(compare).toHaveCount(0);
    // its details, in a window of its own: the gallery does not have this picture
    const [artifact] = await (await request.get(`/api/images/${made.id}/artifacts`)).json() as { sha256: string; image: number | null }[];
    expect(artifact.image).toBeNull();
    await kept.click({ button: 'right' });
    await page.getByRole('menuitem', { name: 'Show details' }).click();
    const own = page.getByRole('dialog', { name: 'Before hires pass' });
    await expect(own.getByText(artifact.sha256.slice(0, 16))).toBeVisible();
    await expect(own.getByRole('button', { name: "Copy the file's hash" })).toBeVisible();
    await own.getByRole('button', { name: 'Add to gallery' }).click();  // now an image like any other: in the side panel
    await expect(own).toHaveCount(0);
    await expect(panel.locator('[data-name]')).toContainText(artifact.sha256.slice(0, 16));  // its name, until it has one
    const found = await (await request.get('/api/images', { params: { q: artifact.sha256, meta: 'all' } })).json();
    expect(found.items.length).toBe(2);  // found by its hash: itself, and the image it is an artifact of
    await request.post('/api/images/delete', { data: { items: found.items.filter((x: { id: number }) => x.id !== made.id).map((x: { id: number; v: string }) => ({ id: x.id, v: x.v })), for_good: true } });
  } finally {
    await request.post('/api/test/engine?paused=true');
    await request.post('/api/test/unmake');
  }
});

test('the prompt helper: your words rewritten for the model family, your correction used and kept for the next rewrites', async ({ page, request }) => {
  test.setTimeout(75_000);  // many steps and two rewrites: about 20 seconds on a quiet machine
  const all = async () => { const q = await (await request.get('/api/queue')).json(); return [...q.running.map((j: { id: string }) => j.id), ...(await (await request.get('/api/queue/ids')).json()).ids]; };
  await request.post('/api/queue/cancel', { data: { ids: await all() } });
  await request.put('/api/queue/paused', { data: { paused: false } });
  await request.post('/api/test/engine?paused=false&seconds=0.2');
  try {
    await cards(page).first().click({ button: 'right' });
    await menu(page).getByText('New task...').click();
    const task = page.getByRole('dialog', { name: 'New task' });
    // Start from: what the prompt is, chosen and then applied
    const field = task.getByLabel('Prompt', { exact: true }), own = await field.inputValue();
    const from = task.getByRole('combobox', { name: 'Start from' });
    const startFrom = async (option: string) => {
      await from.click();
      await page.getByRole('listbox', { name: 'Start from' }).getByRole('option', { name: option, exact: true }).click();
      await task.getByRole('button', { name: 'Apply', exact: true }).click();
    };
    await startFrom('Empty');
    await expect(field).toHaveValue('');
    await startFrom("The image's prompt");
    await expect(field).toHaveValue(own);
    // its picture described: without a language model that can see, the window says which one to download
    await startFrom('Describe the picture...');
    const describing = page.getByRole('dialog', { name: 'Describe the picture' });
    await expect(describing.getByText('No language model that can see is installed')).toBeVisible();
    await expect(describing.getByRole('button', { name: 'Describe', exact: true })).toBeDisabled();
    await page.keyboard.press('Escape');
    await expect(describing).toHaveCount(0);
    await startFrom('Rewrite...');
    const helper = page.getByRole('dialog', { name: 'Rewrite the prompt' });
    await expect(helper.getByLabel('Your words')).not.toHaveValue('');  // the prompt as it is, to start from
    const style = helper.getByRole('combobox', { name: 'Style' });
    const was = await style.inputValue();
    await style.click();  // its list opens over the window (a window opened over another), and a style can be picked
    const list = page.getByRole('listbox', { name: 'Style' });
    const other = list.getByRole('option').filter({ hasNotText: was }).first();
    const picked = (await other.textContent())?.trim() ?? '';
    await other.click();
    await expect(style).toHaveValue(picked);
    await style.click();
    await list.getByRole('option', { name: was, exact: true }).click();
    await expect(style).toHaveValue(was);
    await helper.getByLabel('Your words').fill('un zorro rojo en la nieve');
    await helper.getByRole('button', { name: 'Rewrite', exact: true }).click();
    const result = helper.getByLabel('Rewritten prompt');
    await expect(result).toHaveValue('Rewritten: un zorro rojo en la nieve', { timeout: 30_000 });  // (a job, as below)
    await result.fill('photo, red fox, fresh snow, morning light');  // corrected
    await helper.getByRole('button', { name: 'Use' }).click();
    await expect(helper).toHaveCount(0);
    await expect(task.getByLabel('Prompt', { exact: true })).toHaveValue('photo, red fox, fresh snow, morning light');
    // the next rewrite of something like it is given that correction
    await task.getByRole('button', { name: 'Apply', exact: true }).click();  // (Start from is still Rewrite)
    await helper.getByLabel('Your words').fill('un zorro rojo en la nieve, de noche');
    await helper.getByRole('button', { name: 'Rewrite', exact: true }).click();
    await expect(helper.getByText('1 past corrections used')).toBeVisible({ timeout: 30_000 });  // a rewrite is a job: seconds, more on a busy machine
    await page.keyboard.press('Escape');
    await expect(helper).toHaveCount(0);
    await expect(task).toBeVisible();  // Esc closed the helper only
  } finally {
    await request.post('/api/test/engine?paused=true');
  }
});

test('the gallery shows one kind of file at a time: images unless another is picked', async ({ page }) => {
  await page.goto('/#tab=gallery');
  await expect(cards(page).first()).toBeVisible();
  await expect(page.getByRole('button', { name: 'Images', exact: true })).toHaveAttribute('aria-pressed', 'true');
  await page.getByRole('button', { name: 'Videos', exact: true }).click();
  await expect(cards(page)).toHaveCount(0);  // this library has none
  await page.getByRole('button', { name: 'All', exact: true }).click();
  await expect(cards(page).first()).toBeVisible();
});

test('a filter about images is shown off while videos are listed, and applies again as it was with images', async ({ page, request }) => {
  const it = (await (await request.get('/api/images', { params: { limit: 1 } })).json()).items[0];
  await request.put('/api/attributes/flaws/values', { data: { images: [it.id], value: ['hands'] } });
  await page.goto('/#tab=gallery');
  const flaws = page.locator('aside').getByRole('button', { name: /^hands/ }).first();
  await flaws.click();
  await expect(cards(page)).toHaveCount(1);
  await page.getByRole('button', { name: 'Videos', exact: true }).click();
  await expect(page.locator('[data-away="flaws"]')).toBeVisible();  // off, not cleared
  await expect(page.locator('[data-away="flaws"]').getByRole('button', { name: /^hands/ })).toBeVisible();
  await expect(page.getByText(/filter was cleared/)).toHaveCount(0);
  await page.getByRole('button', { name: 'Images', exact: true }).click();
  await expect(page.locator('[data-away="flaws"]')).toHaveCount(0);
  await expect(cards(page)).toHaveCount(1);  // picked as it was
});

test('Convert to video: a family opens New task on it, for one picture or several; a longer video is made in parts', async ({ page }) => {
  await page.goto('/#tab=gallery');
  const wan = async (label = 'Convert to video', card = 0) => {
    await cards(page).nth(card).click({ button: 'right' });
    await menu(page).getByText(label, { exact: true }).hover();
    await menu(page).getByText('Wan...', { exact: true }).click();
  };
  await wan();
  const task = page.getByRole('dialog', { name: 'New task' });
  await expect(task.getByText('Image to video (Wan 2.2, 4 steps)')).toBeVisible();  // the family's usual template, named by its title
  await expect(task.getByText(/wan2\.2_i2v_high_noise_14B_fp8_scaled/).first()).toBeVisible();  // this engine has no Wan: its files offered
  // the picture's prompt is SDXL tags, which Wan does not read: the prompt starts empty, the tags shown in it until typed over
  const field = task.getByLabel('Prompt', { exact: true });
  await expect(field).toHaveValue('');
  expect(await field.getAttribute('placeholder')).toBeTruthy();
  // several pictures: for all of them, with the family's model; a story from your words is one of its workflows
  await page.reload();
  await cards(page).nth(0).click({ modifiers: ['Control'] });
  await cards(page).nth(1).click({ modifiers: ['Control'] });
  await wan('Convert 2 to video', 1);
  await expect(task.getByRole('combobox', { name: 'Model' })).toHaveValue(/wan2\.2_i2v_high_noise/);  // the template's model, not the pictures'
  await expect(task.getByText("Each image's own")).toHaveCount(0);  // the pictures' LoRAs are not the video model's: only those listed here
  const more = page.getByRole('dialog', { name: 'More settings' });
  await task.getByRole('button', { name: /More settings/ }).click();
  await more.getByRole('combobox', { name: 'Workflow' }).click();
  await page.getByRole('option', { name: /A story in 3 parts/ }).click();
  await more.getByRole('button', { name: 'Done' }).click();
  await expect(task.getByText('Your words', { exact: true })).toBeVisible();  // one story: the prompt helper writes each part's prompt from it
  // longer than one go is good for: in parts, with a prompt for each
  await page.reload();
  await wan();
  const parts = task.getByRole('textbox', { name: 'Parts' });
  const seconds = task.getByRole('textbox', { name: 'Seconds' }), how = task.getByRole('radiogroup', { name: 'How it is made' });
  await field.fill('a dog runs');
  await expect(seconds).toHaveValue('5');
  await expect(parts).toHaveCount(0);
  await seconds.fill('12');
  await seconds.press('Enter');
  await expect(parts).toHaveValue('3');
  await expect(task.getByText(/Long video, a prompt per part/)).toBeVisible();
  await parts.fill('12');
  await expect(seconds).toHaveValue('57.3');  // 81 frames, then 76 more for each part, at 16 a second
  await expect(task.getByLabel('Negative', { exact: true })).toBeVisible();
  await task.getByRole('button', { name: 'Next prompt' }).click();
  await expect(task.getByText('2 of 12')).toBeVisible();
  await expect(task.locator('textarea:visible').first()).toHaveValue('a dog runs');  // not the template's own example
  await expect(task.getByLabel('Negative', { exact: true })).toBeVisible();  // every part's: the one negative they share
  await how.getByText('In one go').click();
  await expect(task.getByText('Image to video (Wan 2.2, 4 steps)')).toBeVisible();
  await expect(seconds).toHaveValue('5');
  await expect(parts).toHaveCount(0);
});

test("a video's details say how it was made: its files, its length, its parts, its sound and its workflow's settings", async ({ page }) => {
  const facts = [['model', 'kind', 'Image to video'], ['model', 'workflow', 'Image to video with sound (MiniMax H3)'], ['model', 'text encoder', 'qwen3vl_32b'], ['model', 'audio VAE', 'h3_audio'],
    ['video', 'made', 'in 2 parts'], ['video', 'sound', 'made with the video'], ['settings', 'megapixels', '0.4'], ['applied', 'how much slower', '2']].map(([group, label, value]) => ({ group, label, value }));
  await page.route(/\/api\/images\/\d+$/, async r => { const x = await r.fetch(); await r.fulfill({ response: x, json: { ...await x.json(), facts, fps: 24, frame_count: 124, cfg: null, applied_with: 'Slower' } }); });
  await page.goto('/#tab=gallery');
  await details(cards(page).first());
  const panel = page.getByRole('complementary', { name: 'Details' });
  await expect(panel.locator('h4 button')).toHaveText([/Frames/, /Attributes/, /Model/, /Sampling/, /Video/, /Settings/, /Enhancement/, /Prompt/, /Similar/, /File/]);
  for (const text of ['Image to video with sound (MiniMax H3)', 'h3_audio', '5.2 s · 124 frames · 24 fps', 'in 2 parts', 'made with the video', '0.4', 'how much slower'])
    await expect(panel.getByText(text, { exact: true })).toBeVisible();
  await expect(panel.getByText('cfg', { exact: true })).toHaveCount(0);  // nothing to say: no row
});

test('Convert to video, several pictures: one video from all of them, in the order they are put', async ({ page }) => {
  await page.goto('/#tab=gallery');
  const pick = async (n: number) => { for (let i = 0; i < n; i++) await cards(page).nth(i).click({ modifiers: ['Control'] }); };
  await pick(3);
  await cards(page).nth(1).click({ button: 'right' });
  await menu(page).getByText('Convert 3 to video', { exact: true }).hover();
  await expect(menu(page).getByText('A video of each', { exact: true })).toBeVisible();
  await expect(menu(page).getByText(/^First to last frame/)).toHaveCount(0);  // those take two
  await menu(page).getByText('Characters in a new scene (MiniMax H3)...', { exact: true }).click();
  const w = page.getByRole('dialog', { name: /Characters from pictures/ });
  const pictures = w.getByRole('listitem').filter({ has: page.getByRole('button', { name: /^Move picture/ }) });
  await expect(pictures).toHaveCount(3);
  await expect(pictures.nth(2)).toContainText('Picture 3');
  const prompt = w.getByLabel('Prompt', { exact: true });
  await expect(prompt).toHaveValue('');
  await expect(prompt).toHaveAttribute('placeholder', /The man in picture 1/);
  // moved: the pictures change places, the names stay
  const srcs = () => pictures.locator('img').evaluateAll(l => l.map(i => i.getAttribute('src')));
  const [a, b, c] = await srcs();
  await w.getByRole('button', { name: 'Move picture 1' }).press('ArrowRight');
  await expect.poll(srcs).toEqual([b, a, c]);
  const from = (await pictures.nth(2).locator('img').boundingBox())!, to = (await pictures.nth(0).locator('img').boundingBox())!;
  await page.mouse.move(from.x + 40, from.y + 40);
  await page.mouse.down();
  await page.mouse.move(to.x + 60, to.y + 40, { steps: 4 });
  await page.mouse.move(to.x + 10, to.y + 40, { steps: 4 });
  await page.mouse.up();
  await expect.poll(srcs).toEqual([c, b, a]);
  await expect(pictures.nth(0)).toContainText('Picture 1');
  // queued as they now stand, once
  await page.route(/\/api\/apply\/\d+\/settings/, async r => { const x = await r.fetch(); await r.fulfill({ response: x, json: { ...await x.json(), missing: [] } }); });
  await page.keyboard.press('Escape');
  await page.getByRole('button', { name: 'Discard' }).click();
  await cards(page).nth(1).click({ button: 'right' });
  await menu(page).getByText('Convert 3 to video', { exact: true }).hover();
  await menu(page).getByText('Characters in a new scene (MiniMax H3)...', { exact: true }).click();
  await expect(w.getByText('Write the prompt first.')).toBeVisible();
  await w.getByRole('button', { name: 'Move picture 1' }).press('ArrowRight');
  await expect.poll(srcs).toEqual([b, a, c]);
  await prompt.fill('The man in picture 1 waves.');
  let sent: { image_ids: number[] } | null = null;
  await page.route('**/api/apply', async r => { if (r.request().method() !== 'POST') return r.fallback(); sent = r.request().postDataJSON(); await r.fulfill({ json: { sent: 1, adding: 0, skipped: 0, failed: 0, reasons: [], prompt_ids: [] } }); });
  await w.getByRole('button', { name: 'Queue', exact: true }).click();
  await expect(w).toHaveCount(0);
  const { items } = await (await page.request.get('/api/images?limit=200')).json() as { items: { id: number; thumb: string }[] };
  expect(sent!.image_ids).toEqual([b, a, c].map(src => items.find(i => i.thumb === src)!.id));
  // two: a video from the first to the last is offered too
  await page.reload();
  await pick(2);
  await cards(page).nth(1).click({ button: 'right' });
  await menu(page).getByText('Convert 2 to video', { exact: true }).hover();
  await menu(page).getByText('First to last frame (Wan 2.2)...', { exact: true }).click();
  await expect(page.getByRole('dialog', { name: /First frame to last frame/ }).getByRole('listitem').filter({ hasText: 'Last frame' })).toBeVisible();
});

test('Convert to video, in Tools: a family hidden or moved is so in the menu; your own workflows are under Custom', async ({ page, request }) => {
  const template = await (await request.get('/api/canvas/template?path=local:shelf/Video/wan22_image_to_video.json')).json();
  expect((await request.put('/api/canvas/workflow', { data: { path: 'my camera', workflow: template } })).ok()).toBe(true);
  await page.goto('/#tab=tools&tool=convert');
  const shown = (name: string) => page.getByRole('switch', { name: `Show ${name}`, exact: true });
  await expect(shown('Wan')).toBeChecked();
  await expect(shown('Custom')).toBeChecked();
  await shown('LTX').click();
  await expect(shown('LTX')).not.toBeChecked();
  await expect.poll(async () => (await (await request.get('/api/prefs')).json()).find((p: { key: string }) => p.key === 'convert.menu.families').value).toContain('-ltx');
  await page.goto('/#tab=gallery');
  await page.reload();
  await cards(page).first().click({ button: 'right' });
  await menu(page).getByText('Convert to video', { exact: true }).hover();
  await expect(menu(page).getByText('Wan...', { exact: true })).toBeVisible();
  await expect(menu(page).getByText('LTX...', { exact: true })).toHaveCount(0);
  await menu(page).getByText('Custom', { exact: true }).hover();
  await menu(page).getByText('my camera...', { exact: true }).click();
  await expect(page.getByRole('dialog', { name: 'New task' }).getByText(/my camera/).first()).toBeVisible();
  await request.put('/api/prefs', { data: { key: 'convert.menu.families', value: null } });
  await request.delete('/api/canvas/workflow?path=my camera');
});

test('Fix face: the face is clicked on the first frame before it can be queued; Replace person is the other way', async ({ browser }) => {
  const ctx = await browser.newContext({ serviceWorkers: 'block', viewport: { width: 1440, height: 900 } });
  const page = await ctx.newPage();
  await page.route(/\/api\/images\?/, async r => {  // the first card is a video (this library has none)
    const got = await answered(r); if (!got) return; const { res, body } = got;
    if (body.items?.[0]) body.items[0] = { ...body.items[0], path: 'videos/default/clip.webm', file: '/clip.webm' };
    await r.fulfill({ response: res, json: body });
  });
  await page.route(/\/api\/apply\/\d+\/settings\?.*fix_face/, async r => {  // an engine with VACE and SAM3 (this one has none)
    const got = await answered(r); if (!got) return; const { res, body } = got;
    await r.fulfill({ response: res, json: { ...body, missing: [] } });
  });
  await page.route(/\/api\/apply\/\d+\/first-frame/, r => r.fulfill({ contentType: 'image/svg+xml',  // 400 x 800, a tall video's first frame
    body: '<svg xmlns="http://www.w3.org/2000/svg" width="400" height="800"><rect width="400" height="800" fill="#345"/></svg>' }));
  let sent: Record<string, unknown> | null = null;
  await page.route(/\/api\/apply$/, async r => {
    if (r.request().method() !== 'POST') return r.fallback();
    sent = r.request().postDataJSON();
    await r.fulfill({ json: { sent: 1, adding: 0, skipped: 0, failed: 0, reasons: [], prompt_ids: [] } });
  });
  const asked: string[] = [];  // who a click picks: SAM3's answer, the frame with the rest dimmed
  await page.route(/\/api\/apply\/\d+\/picked$/, async r => { asked.push(r.request().postDataJSON().points); await r.fulfill({ json: { prompt_id: 'pick1' } }); });
  await page.route(/\/api\/canvas\/run\/pick1$/, r => r.fulfill({ json: { done: ['8'], node: null, error: null, finished: true, progress: null,
    outputs: { 8: { images: [{ filename: 'picked.png', subfolder: '', type: 'temp' }] } } } }));
  await page.route(/\/api\/canvas\/view\?.*picked\.png/, r => r.fulfill({ contentType: 'image/svg+xml',
    body: '<svg xmlns="http://www.w3.org/2000/svg" width="400" height="800"><rect width="400" height="800" fill="#111"/></svg>' }));
  await page.goto('/#tab=gallery');
  await expect(cards(page).first().getByLabel('Video')).toBeVisible();
  await cards(page).first().click({ button: 'right' });
  await menu(page).getByText('Enhance', { exact: true }).hover();
  await expect(menu(page).getByText('Replace person...', { exact: true })).toBeVisible();  // the whole person drawn again: the other way
  await menu(page).getByText('Fix face...', { exact: true }).click();
  const dialog = page.getByRole('dialog', { name: /Fix a face/ });
  const frame = dialog.getByRole('img', { name: 'First frame: click the face' });
  await expect(frame).toBeVisible();
  await expect(dialog.getByText('Click the face on the first frame.')).toBeVisible();
  await expect(dialog.getByText('Click the face', { exact: true })).toBeVisible();  // under the frame
  await expect(dialog.getByRole('button', { name: 'Queue', exact: true })).toBeDisabled();
  const box = (await frame.boundingBox())!;
  await frame.click({ position: { x: box.width / 4, y: box.height / 2 } });  // a quarter across, halfway down: (100, 400) on the frame
  const ring = dialog.getByRole('button', { name: 'Remove point 1' });
  await expect(ring).toBeVisible();
  const r = (await ring.boundingBox())!;  // drawn where it was clicked, on a picture narrower than the space it sits in
  expect(Math.abs(r.x + r.width / 2 - (box.x + box.width / 4))).toBeLessThan(3);
  expect(Math.abs(r.y + r.height / 2 - (box.y + box.height / 2))).toBeLessThan(3);
  // a second click moves it: one person, one ring
  await frame.click({ position: { x: box.width / 2, y: box.height / 4 } });
  await expect(dialog.getByRole('button', { name: /^Remove point/ })).toHaveCount(1);
  await frame.click({ position: { x: box.width / 4, y: box.height / 2 } });
  await expect(dialog.getByRole('button', { name: /^Remove point/ })).toHaveCount(1);
  // who it picks: shown on the frame, asked once the clicks settle
  await expect(dialog.getByText('The bright part is who was found.')).toBeVisible();
  await expect(dialog.getByRole('img', { name: 'First frame: click the face' })).toHaveAttribute('src', /picked\.png/);
  expect(asked.length).toBeGreaterThanOrEqual(1);
  expect(JSON.parse(asked.at(-1)!)).toHaveLength(1);
  // the person picked: a click outside the window (a touchpad's stray tap) asks before losing it
  await page.keyboard.press('Escape');
  const discard = page.getByRole('dialog', { name: 'Discard your changes?' });
  await expect(discard).toBeVisible();
  await discard.getByRole('button', { name: 'Keep editing' }).click();
  await expect(dialog.getByRole('button', { name: /^Remove point/ })).toHaveCount(1);
  await dialog.getByRole('button', { name: 'Queue', exact: true }).click();
  await expect(dialog).toHaveCount(0);
  const person = JSON.parse((sent as unknown as { values: { Face: string } }).values.Face) as { x: number; y: number }[];
  expect(person).toHaveLength(1);
  expect(Math.abs(person[0].x - 100)).toBeLessThan(4);  // in the frame's own pixels, whatever size it is shown at
  expect(Math.abs(person[0].y - 400)).toBeLessThan(4);
  await ctx.close();
});

test("a video's Extend and Enhance menus: the templates that work on a video, each with a window for its settings", async ({ browser }) => {
  const ctx = await browser.newContext({ serviceWorkers: 'block', viewport: { width: 1440, height: 900 } });  // the page's requests, seen by the test
  const page = await ctx.newPage();
  await page.route(/\/api\/images\?/, async r => {  // the first card is a video (this library has none)
    const got = await answered(r); if (!got) return; const { res, body } = got;
    if (body.items?.[0]) body.items[0] = { ...body.items[0], path: 'videos/default/clip.webm', file: '/clip.webm', extended_from: 77, applied_with: 'Extend' };  // made by extending another
    await r.fulfill({ response: res, json: body });
  });
  let asked = '', sent: Record<string, unknown> | null = null;
  await page.route(/\/api\/apply\/\d+\?/, async r => {  // the server's answer for a real video: the template, the video in its loader
    asked = new URL(r.request().url()).searchParams.get('path') ?? '';
    await r.fulfill({ response: await r.fetch({ url: `/api/canvas/template?path=${encodeURIComponent(asked)}` }) });
  });
  await page.route(/\/api\/apply\/\d+\/settings\?.*extend/, async r => {  // an engine with Wan 2.2 (this one has none)
    const got = await answered(r); if (!got) return; const { res, body } = got;  // a try made again: the seed it was made with
    await r.fulfill({ response: res, json: { ...body, missing: [], ...(r.request().url().includes('retry=true') ? { seed: 1234 } : {}) } });
  });
  await page.route(/\/api\/apply$/, async r => {
    if (r.request().method() !== 'POST') return r.fallback();
    sent = r.request().postDataJSON();
    await r.fulfill({ json: { sent: 1, adding: 0, skipped: 0, failed: 0, reasons: [], prompt_ids: [] } });
  });
  await page.route(/\/api\/images\/\d+\/artifacts$/, r => r.fulfill({ json: [  // made by extending another video
    { id: 77, kind: 'extended', label: 'Before extending', ord: 1, file: '/clip.webm', thumb: '/clip.webm', width: 64, height: 64 }] }));
  await page.goto('/#tab=gallery');
  await expect(cards(page).first().getByLabel('Video')).toBeVisible();
  const open = (group: 'Enhance' | 'Extend') => async () => {
    await cards(page).first().click({ button: 'right' });
    await menu(page).getByText(group, { exact: true }).hover();
  };
  const enhance = open('Enhance'), extend = open('Extend');
  await enhance();
  for (const name of ['Smoother motion...', 'Slower...', 'Upscale 2×...', 'Upscale 2×, more detail...']) await expect(menu(page).getByText(name, { exact: true })).toBeVisible();
  await expect(menu(page).getByText('Face...', { exact: true })).toHaveCount(0);  // a picture's steps: not for a video
  await expect(menu(page).getByText('Extend...', { exact: true })).toHaveCount(0);  // making it longer: a menu of its own
  await page.keyboard.press('Escape');
  await extend();
  await expect(menu(page).getByText('Undo extension', { exact: true })).toBeVisible();
  await expect(menu(page).getByText('Extend...', { exact: true })).toHaveCount(0);  // two of Wan's ways: under Wan, not beside the families
  await expect(menu(page).getByText(/^Retry extension/)).toHaveText(['Retry extension...']);  // the way it was made, alone
  await menu(page).getByText('Wan', { exact: true }).hover();
  await expect(menu(page).getByText('Extend, same person...', { exact: true })).toBeVisible();
  // and every family that makes a video from a picture: one workflow opens its window, several are a menu of their own
  await menu(page).getByText('Kandinsky 5...', { exact: true }).click();
  await expect(page.getByRole('dialog', { name: /Extend a video: Image to video \(Kandinsky 5, 50 steps\)/ }).getByLabel('Prompt', { exact: true })).toBeVisible();
  await page.keyboard.press('Escape');
  await extend();
  await menu(page).getByText('MiniMax H3', { exact: true }).hover();
  await menu(page).getByText('Image to video with sound (MiniMax H3)...', { exact: true }).click();
  await expect(page.getByRole('dialog', { name: /MiniMax H3/ }).getByLabel('Seconds')).toBeVisible();
  await page.keyboard.press('Escape');
  await extend();
  // Extend: the settings on the template's box, the prompt first; a change goes with the job
  await menu(page).getByText('Wan', { exact: true }).hover();
  await menu(page).getByText('Extend...', { exact: true }).click();
  const dialog = page.getByRole('dialog', { name: /Extend a video/ });
  await expect(dialog.getByLabel('Prompt')).toBeVisible();
  await expect(dialog.getByLabel('seed', { exact: true })).toHaveCount(0);  // the seed: New task's choice instead of a field
  await expect(dialog.getByLabel('Random seeds', { exact: true })).toBeChecked();
  await dialog.getByLabel('Prompt').fill('She waves at the camera.');
  await dialog.getByRole('button', { name: 'Queue', exact: true }).click();
  await expect(dialog).toHaveCount(0);
  expect(sent).toEqual({ path: 'local:shelf/Video/wan22_extend_video.json', image_ids: [expect.any(Number)], front: false, retry: false,
    seeds: { mode: 'random', count: 1, spec: '1-100' }, values: { Prompt: 'She waves at the camera.' }, keep_original: false });
  // opened again: the template's settings, not the last window's; a range of seeds goes with the job
  await extend();
  await menu(page).getByText('Wan', { exact: true }).hover();
  await menu(page).getByText('Extend...', { exact: true }).click();
  await expect(dialog.getByLabel('Prompt')).not.toHaveValue('She waves at the camera.');
  await dialog.getByLabel('Seeds to use').fill('42-44');
  await dialog.getByRole('switch', { name: 'Keep the original' }).click();  // the video stays in the gallery too
  await dialog.getByRole('button', { name: 'Queue 3', exact: true }).click();
  await expect(dialog).toHaveCount(0);
  expect(sent).toMatchObject({ seeds: { mode: 'list', spec: '42-44' }, keep_original: true });
  // several takes of the same part at once, each with its own random seed
  await extend();
  await menu(page).getByText('Wan', { exact: true }).hover();
  await menu(page).getByText('Extend...', { exact: true }).click();
  const count = dialog.getByLabel('How many random seeds');
  await expect(count).toHaveValue('1');  // the window has its settings: typing now is kept
  await count.click();
  await page.keyboard.press('Control+a');
  await page.keyboard.type('3');
  await count.blur();
  await dialog.getByRole('button', { name: 'Queue 3', exact: true }).click();
  await expect(dialog).toHaveCount(0);
  expect(sent).toMatchObject({ seeds: { mode: 'random', count: 3 } });
  // a video made by extending another: Retry extension starts from the video before, Undo extension puts it back
  let settingsAsked = '', undone = false;
  page.on('request', q => { if (/\/api\/apply\/\d+\/settings/.test(q.url())) settingsAsked = q.url(); });
  await page.route(/\/api\/images\/\d+\/undo-extension$/, r => { undone = true; return r.fulfill({ json: { id: 5 } }); });
  await extend();
  await menu(page).getByText('Retry extension...', { exact: true }).click();
  await expect(dialog.getByText('From the video before this extension')).toBeVisible();
  expect(settingsAsked).toContain('artifact=77');
  expect(settingsAsked).toContain('retry=true');
  // the video tried again: to the trash unless kept
  await expect(dialog.getByRole('switch', { name: 'Keep the current video' })).not.toBeChecked();
  await expect(dialog.getByRole('radio', { name: 'This same seed (1234)' })).toBeChecked();  // the try's own seed, until changed
  await dialog.getByRole('button', { name: 'Queue', exact: true }).click();
  await expect(dialog).toHaveCount(0);
  expect(sent).toMatchObject({ artifact: 77, retry: true, keep_original: false, seeds: { mode: 'list', spec: '1234' } });
  await extend();
  await menu(page).getByText('Undo extension', { exact: true }).click();
  await expect(page.getByText('The extension is in the trash. The video before it is back in the gallery.')).toBeVisible();
  expect(undone).toBe(true);
  // Open in canvas: the whole template, the video in it
  await enhance();
  await menu(page).getByText('Slower...', { exact: true }).click();
  // a model file the engine lacks: offered for download, and the job waits for it
  await expect(page.getByRole('dialog').getByText('film_net_fp16.safetensors')).toBeVisible();
  await expect(page.getByRole('dialog').getByRole('button', { name: /Download/ }).first()).toBeVisible();
  await expect(page.getByRole('dialog').getByRole('button', { name: 'Queue', exact: true })).toBeDisabled();
  await page.getByRole('dialog').getByRole('button', { name: 'Open in canvas' }).click();
  expect(asked).toBe('local:shelf/Video/slower_video.json');
  await expect(page.locator('.react-flow__node').filter({ hasText: 'Slower video' }).getByText('How much slower')).toBeVisible();
  await ctx.close();
});

test('Add files: a photograph from the device goes into the gallery, in the collection given', async ({ page }) => {
  const total = async () => (await (await page.request.get('/api/images', { params: { collection: 'scans', meta: 'all' } })).json()).total as number;
  await page.goto('/#tab=gallery');
  await expect(cards(page).first()).toBeVisible();
  const before = await total();
  // a small JPEG, as a phone or a scanner makes
  const jpeg = Buffer.from('/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAA0JCgsKCA0LCgsODg0PEyAVExISEyccHhcgLikxMC4pLSwzOko+MzZGNywtQFdBRkxOUlNSMj5aYVpQYEpRUk//2wBDAQ4ODhMREyYVFSZPNS01T09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT09PT0//wAARCAAGAAgDASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwCSiiivBPbP/9k=', 'base64');
  const chooser = page.waitForEvent('filechooser');
  await page.getByRole('button', { name: 'Add files' }).click();
  await (await chooser).setFiles([{ name: 'scan.jpg', mimeType: 'image/jpeg', buffer: jpeg }, { name: 'notes.txt', mimeType: 'text/plain', buffer: Buffer.from('x') }]);
  const ask = page.getByRole('dialog', { name: 'Add 2 files to the gallery' });
  await ask.getByLabel('Collection').fill('scans');
  await ask.getByRole('button', { name: 'Add', exact: true }).click();
  await expect(page.getByText('1 file added. It shows in the gallery in a moment. The gallery now shows files without metadata too.')).toBeVisible();
  await expect(page.getByText(/notes\.txt: \.txt is not a kind of file ComfyShelf keeps\./)).toBeVisible();  // the one refused, and why
  await expect.poll(total, { timeout: 30_000 }).toBe(before + 1);  // it arrived, as a new result does
  await expect(cards(page).filter({ hasText: 'scans' }).first()).toBeVisible({ timeout: 20_000 });  // and it is there to see, though it has no metadata
  const got = await (await page.request.get('/api/images', { params: { collection: 'scans', meta: 'all' } })).json();
  expect(got.items[0].path).toMatch(/\.png$/);  // kept as a PNG
});

test("a picture's Enhance menu has Restore photograph, and its result offers Retry from the original", async ({ page }) => {
  let sent: Record<string, unknown> | null = null;
  await page.route(/\/api\/images\?/, async r => {  // the first card: a picture a template was applied to (its original is artifact 55)
    const got = await answered(r); if (!got) return; const { res, body } = got;
    if (body.items?.[0]) body.items[0] = { ...body.items[0], applied_from: 55, applied_with: 'Restore photograph' };
    await r.fulfill({ response: res, json: body });
  });
  await page.route(/\/api\/apply\/\d+\/settings\?/, async r => {  // an engine with the template's models (this one has none)
    const got = await answered(r); if (!got) return; const { res, body } = got;
    await r.fulfill({ response: res, json: { ...body, missing: [] } });
  });
  await page.route(/\/api\/apply$/, async r => {
    if (r.request().method() !== 'POST') return r.fallback();
    sent = r.request().postDataJSON();
    await r.fulfill({ json: { sent: 1, adding: 0, skipped: 0, failed: 0, reasons: [], prompt_ids: [] } });
  });
  await page.goto('/#tab=gallery');
  await reloadList(page);  // the list read again, through the answers above
  const enhance = async () => {
    await cards(page).first().click({ button: 'right' });
    await menu(page).getByText('Enhance', { exact: true }).hover();
  };
  await enhance();
  await expect(menu(page).getByText('Retry: Restore photograph...', { exact: true })).toBeVisible();
  await menu(page).getByText('Restore photograph...', { exact: true }).click();
  const dialog = page.getByRole('dialog', { name: /Restore/ });
  for (const name of ['Colourise', 'Keep the photograph', 'Enlarge 2×']) await expect(dialog.getByRole('switch', { name, exact: true })).toBeVisible();
  await expect(dialog.getByRole('switch', { name: 'Keep the photograph', exact: true })).toBeChecked();
  await expect(dialog.getByRole('switch', { name: 'Enlarge 2×', exact: true })).not.toBeChecked();
  await dialog.getByRole('switch', { name: 'Colourise', exact: true }).click();
  await dialog.getByRole('button', { name: 'Queue', exact: true }).click();
  await expect(dialog).toHaveCount(0);
  expect(sent).toMatchObject({ path: 'local:shelf/Edit/restore_photo.json', retry: false, values: { Colourise: true } });
  expect((sent as { artifact?: number } | null)?.artifact ?? null).toBeNull();
  // again, from the original it started from
  await enhance();
  await menu(page).getByText('Retry: Restore photograph...', { exact: true }).click();
  await expect(dialog.getByRole('switch', { name: 'Keep the photograph', exact: true })).toBeVisible();
  await dialog.getByRole('button', { name: 'Queue', exact: true }).click();
  await expect(dialog).toHaveCount(0);
  expect(sent).toMatchObject({ path: 'local:shelf/Edit/restore_photo.json', artifact: 55, retry: true });
});

test("a video's menu has Enhance every time, also after the page has been open a while", async ({ browser }) => {
  const ctx = await browser.newContext({ serviceWorkers: 'block', viewport: { width: 1440, height: 900 } });
  const page = await ctx.newPage();
  await page.clock.install();
  await page.route(/\/api\/images\?/, async r => {  // the first card is a video (this library has none)
    const got = await answered(r); if (!got) return; const { res, body } = got;
    if (body.items?.[0]) body.items[0] = { ...body.items[0], path: 'videos/default/clip.webm', file: '/clip.webm' };
    await r.fulfill({ response: res, json: body });
  });
  await page.goto('/#tab=gallery');
  await expect(cards(page).first().getByLabel('Video')).toBeVisible();
  for (const wait of ['00:01', '06:00']) {  // the first menu, then one after the cache's five minutes
    await page.clock.fastForward(wait);
    await cards(page).first().click({ button: 'right' });
    await expect(menu(page).getByText('Enhance', { exact: true })).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(menu(page)).toHaveCount(0);
  }
  await ctx.close();
});

test('a template window: a missing model drops away when another is picked for its setting, and Queue is enabled', async ({ browser }) => {
  const ctx = await browser.newContext({ serviceWorkers: 'block', viewport: { width: 1440, height: 900 } });
  const page = await ctx.newPage();
  await page.route(/\/api\/images\?/, async r => {  // the first card is a video (this library has none)
    const got = await answered(r); if (!got) return; const { res, body } = got;
    if (body.items?.[0]) body.items[0] = { ...body.items[0], path: 'videos/default/clip.webm', file: '/clip.webm' };
    await r.fulfill({ response: res, json: body });
  });
  await page.route(/\/api\/apply\/\d+\/settings\?.*extend/, async r => {  // the base model missing, a remix offered in its setting
    const got = await answered(r); if (!got) return; const { res, body } = got;
    const high = body.settings.find((s: { name: string }) => s.name === 'Wan high-noise model');
    high.options = [high.value, 'Wan/remix_i2v_high.safetensors'];
    await r.fulfill({ response: res, json: { ...body, archived: [{ name: 'wan_vae.safetensors' }, { name: high.value, setting: high.name }],
      missing: [{ name: high.value, url: 'https://example.com/m', where: 'models/diffusion_models', setting: high.name }] } });
  });
  await page.goto('/#tab=gallery');
  await expect(cards(page).first().getByLabel('Video')).toBeVisible();
  await cards(page).first().click({ button: 'right' });
  await menu(page).getByText('Extend', { exact: true }).hover();
  await menu(page).getByText('Wan', { exact: true }).hover();
  await menu(page).getByText('Extend...', { exact: true }).click();
  const dialog = page.getByRole('dialog', { name: /Extend a video/ });
  await expect(dialog.getByText('Missing files')).toBeVisible();
  await expect(dialog.getByRole('button', { name: 'Queue', exact: true })).toBeDisabled();
  await expect(dialog.getByText(/are in the archive folder\. This job loads them from there/)).toBeVisible();  // slower, and not missing
  await dialog.getByLabel('Wan high-noise model').click();
  await page.getByRole('option', { name: 'Wan/remix_i2v_high', exact: true }).click();  // shown without its extension
  await expect(dialog.getByText('Missing files')).toHaveCount(0);
  await expect(dialog.getByRole('button', { name: 'Queue', exact: true })).toBeEnabled();
  // the high-noise model picked here is not in the archive folder: only the VAE is said to load from there
  await expect(dialog.getByText(/^wan_vae\.safetensors is in the archive folder\. This job loads it from there/)).toBeVisible();
  // changed, then closed with the ×: asked once, and one Discard closes the window and the question
  await dialog.locator('.mantine-Modal-close').click();
  const discard = page.getByRole('dialog', { name: 'Discard your changes?' });
  await discard.getByRole('button', { name: 'Discard' }).click();
  await expect(dialog).toHaveCount(0);
  await expect(discard).toHaveCount(0);
  await ctx.close();
});

test('a video plays in the side panel, fits it, and zooms inside its player', async ({ browser }) => {
  test.setTimeout(75_000);  // many steps: about 25 seconds on a quiet machine
  const ctx = await browser.newContext({ serviceWorkers: 'block', viewport: { width: 1440, height: 900 },  // the page's requests, seen by the test (not by the app's worker)
    storageState: { cookies: [], origins: [{ origin: new URL(test.info().project.use.baseURL!).origin, localStorage: [{ name: 'comfyshelf', value: '{"state":{"tab":"gallery"},"version":0}' }] }] } });
  const page = await ctx.newPage();
  const clip = await import('fs').then(fs => fs.readFileSync(new URL('./files/clip.webm', import.meta.url)));
  await page.route('**/clip.webm*', r => {  // in parts, as the server sends files: a video that can't be fetched in parts can't be seeked
    const m = /bytes=(\d+)-(\d*)/.exec(r.request().headers()['range'] ?? ''), from = m ? +m[1] : 0, to = m?.[2] ? +m[2] : clip.length - 1;
    return r.fulfill({ status: m ? 206 : 200, body: clip.subarray(from, to + 1), contentType: 'video/webm',
      headers: { 'Accept-Ranges': 'bytes', ...(m ? { 'Content-Range': `bytes ${from}-${to}/${clip.length}` } : {}) } });
  });
  await page.route(/\/api\/images\?/, async r => {  // the first card is a video (this library has none)
    const got = await answered(r); if (!got) return; const { res, body } = got;
    if (body.items?.[0]) body.items[0] = { ...body.items[0], path: 'videos/default/clip.webm', file: '/clip.webm', width: 640, height: 360 };
    await r.fulfill({ response: res, json: body });
  });
  await page.route(/\/api\/images\/\d+(\?|$)/, async r => {  // its frames, as the server lists them for a video
    const got = await answered(r); if (!got) return; const { res, body } = got;
    await r.fulfill({ response: res, json: { ...body, fps: 8, frame_count: 16, frames: [0, 1, 2, 3, 4, 5, 6, 7].map(i => `/test-frame/${i}.png`) } });
  });
  await page.route('**/test-frame/*', r => r.fulfill({ contentType: 'image/png',
    body: Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64') }));
  await page.goto('/#tab=gallery');
  await expect(cards(page).first().getByLabel('Video')).toBeVisible();
  await cards(page).first().click();
  const panel = page.getByRole('complementary', { name: 'Details' }), video = panel.locator('video');
  await expect(video).toBeVisible();
  await expect.poll(() => video.evaluate(v => (v as HTMLVideoElement).videoWidth)).toBe(640);
  const box = (await panel.locator('[data-main]').boundingBox())!, area = (await video.evaluate(v => v.parentElement!.getBoundingClientRect().width));
  expect(box.width).toBeLessThanOrEqual(area + 1);  // it fits the panel
  await video.hover();
  await panel.getByRole('button', { name: 'Zoom in' }).click();
  // the frame is enlarged inside the player: the player, and so its controls, stays where it was and as large
  const before = (await video.boundingBox())!;
  await expect(video).toHaveAttribute('style', /object-view-box: inset\(/);
  expect(await video.boundingBox()).toEqual(before);
  await page.keyboard.press('0');
  await expect(video).not.toHaveAttribute('style', /inset\(/);
  // paused to be looked at: the player's large play button goes after a moment, zooming does not bring it back, a key does
  await video.evaluate((v: HTMLVideoElement) => v.pause());
  await expect(video).toHaveAttribute('data-quiet', '', { timeout: 4000 });
  await page.mouse.wheel(0, -200);
  await page.waitForTimeout(300);
  await expect(video).toHaveAttribute('data-quiet', '');
  await page.keyboard.press('0');
  await expect(video).not.toHaveAttribute('data-quiet');
  await expect(video).toHaveAttribute('data-quiet', '', { timeout: 4000 });  // and goes again
  await video.evaluate((v: HTMLVideoElement) => v.play());
  await expect(video).not.toHaveAttribute('data-quiet');
  // a long press while it plays: twice as fast on the right half, half speed on the left, and as it was once let go, still playing
  const held = (await video.boundingBox())!, rate = () => video.evaluate((v: HTMLVideoElement) => v.playbackRate);
  for (const [x, speed] of [[0.8, 2], [0.2, 0.5]] as const) {
    await page.mouse.move(held.x + held.width * x, held.y + held.height * 0.4);
    await page.mouse.down();
    await expect.poll(rate).toBe(speed);
    await expect(page.getByRole('status').filter({ hasText: `${speed}×` })).toBeVisible();
    await page.mouse.up();
    await expect.poll(rate).toBe(1);
    expect(await video.evaluate((v: HTMLVideoElement) => v.paused)).toBe(false);  // (letting go is not a click)
  }
  // a server that does not answer what the menu asks: the menu opens anyway, at once, without what it could not learn
  const hang = async (r: import('@playwright/test').Route) => { await new Promise(ok => setTimeout(ok, 5000)); await r.fallback().catch(() => {}); };
  await page.route(/\/api\/images\/\d+\/artifacts$/, hang);
  await page.route(/\/api\/apply$/, hang);
  await panel.getByRole('button', { name: 'More actions' }).click();
  await expect(menu(page).getByText('New task...', { exact: true })).toBeVisible({ timeout: 1500 });
  await page.keyboard.press('Escape');
  await page.unroute(/\/api\/images\/\d+\/artifacts$/);
  await page.unroute(/\/api\/apply$/);
  // a right-click on the video: its menu, as on its card
  await expect.poll(async () => {  // once the late answers are in: what they add is there too
    await video.click({ button: 'right' });
    await menu(page).getByText('New task...', { exact: true }).waitFor();
    const n = await menu(page).getByText('Enhance', { exact: true }).count();
    await page.keyboard.press('Escape');
    return n;
  }, { timeout: 15000 }).toBe(1);
  await expect(menu(page)).toHaveCount(0);
  // its frames along a strip: a press near the end takes the video there, paused
  await expect(panel.locator('img[src^="/test-frame/"]')).toHaveCount(8);
  const last = panel.locator('img[src^="/test-frame/7"]'), lastFrame = await settledBox(last);  // the strip's last picture, clear of its handles
  await reaches(last.locator('xpath=../..'), lastFrame.x + lastFrame.width / 2, lastFrame.y + lastFrame.height / 2);  // the strip, under its pictures
  await page.mouse.click(lastFrame.x + lastFrame.width / 2, lastFrame.y + lastFrame.height / 2);
  // there, and paused: playing on its own would pass 1.6 seconds too, but never stop
  await expect.poll(() => video.evaluate(e => { const v = e as HTMLVideoElement; return v.paused && v.currentTime > 1.6; })).toBe(true);
  await page.keyboard.press('Home');  // back to the start
  await expect.poll(() => video.evaluate(e => (e as HTMLVideoElement).currentTime)).toBeLessThan(0.5);
  await video.evaluate(e => (e as HTMLVideoElement).play());
  // the keys of any player: Space pauses and plays, M turns the sound on, Shift+→ a second on
  const v = (k: 'paused' | 'muted' | 'currentTime') => video.evaluate((e, k) => (e as HTMLVideoElement)[k], k);
  await expect.poll(() => v('paused')).toBe(false);
  await page.keyboard.press(' ');
  await expect.poll(() => v('paused')).toBe(true);
  await expect(page.getByRole('dialog')).toHaveCount(0);  // not New task: Space was the video's
  await page.keyboard.press('m');
  expect(await v('muted')).toBe(false);
  const at = await v('currentTime') as number;
  await page.keyboard.press('Shift+ArrowRight');
  await expect.poll(() => v('currentTime')).toBeGreaterThan(at + 0.5);
  await panel.getByRole('button', { name: 'Next' }).click();  // a button just clicked keeps the focus: Space is still the video's
  await panel.getByRole('button', { name: 'Previous' }).click();
  await expect.poll(() => v('paused')).toBe(false);
  await page.keyboard.press(' ');
  await expect.poll(() => v('paused')).toBe(true);
  // F: the same player over the whole screen, the arrows still go from one to the next; Esc back to the panel
  await page.keyboard.press('f');
  await expect(panel).toHaveAttribute('data-full', 'true');
  expect((await video.boundingBox())!.width).toBeGreaterThan(box.width + 100);
  await page.keyboard.press('ArrowRight');
  await expect(video).toHaveCount(0);  // the next card, a picture
  await expect(panel.locator('img[data-main]')).toBeVisible();
  await page.keyboard.press('ArrowLeft');
  await expect(video).toBeVisible();
  expect(await v('muted')).toBe(false);  // the sound as it was left
  await expect(panel).toHaveAttribute('data-full', 'true');
  await page.keyboard.press('Escape');
  await expect(panel).not.toHaveAttribute('data-full');
  await expect(panel).toBeVisible();
  await page.keyboard.press('f');  // at once again: the last one's way out, still under way, doesn't close this one
  await page.waitForTimeout(500);
  await expect(panel).toHaveAttribute('data-full', 'true');
  if (process.env.SHOT) await page.screenshot({ path: '/tmp/full.png' });
  await ctx.close();
});

test('a video the engine is still writing shows in the gallery once it is written, without reloading', async ({ page, request }) => {
  await page.goto('/#tab=gallery');
  await page.getByRole('radio', { name: 'All' }).or(page.getByText('All', { exact: true })).first().click();  // pictures and videos
  const videos = () => page.locator('[data-gallery] [aria-label="Video"]').count();
  const before = await videos();
  try {
    await request.post('/api/test/drop-video');  // half of it, then the rest a second later
    await expect.poll(videos, { timeout: 15_000 }).toBe(before + 1);
  } finally {
    await request.post('/api/test/unmake');
  }
});

test('Trim: a video cut to the frames between a start and an end, chosen frame by frame', async ({ browser }) => {
  const ctx = await browser.newContext({ serviceWorkers: 'block', viewport: { width: 1440, height: 900 } });
  const page = await ctx.newPage();
  const clip = await import('fs').then(fs => fs.readFileSync(new URL('./files/clip.webm', import.meta.url)));  // 16 frames at 8 a second
  await page.route('**/clip.webm*', r => {
    const m = /bytes=(\d+)-(\d*)/.exec(r.request().headers()['range'] ?? ''), from = m ? +m[1] : 0, to = m?.[2] ? +m[2] : clip.length - 1;
    return r.fulfill({ status: m ? 206 : 200, body: clip.subarray(from, to + 1), contentType: 'video/webm',
      headers: { 'Accept-Ranges': 'bytes', ...(m ? { 'Content-Range': `bytes ${from}-${to}/${clip.length}` } : {}) } });
  });
  await page.route(/\/api\/images\?/, async r => {
    const got = await answered(r); if (!got) return; const { res, body } = got;
    if (body.items?.[0]) body.items[0] = { ...body.items[0], path: 'videos/default/clip.webm', file: '/clip.webm', width: 640, height: 360 };
    await r.fulfill({ response: res, json: body });
  });
  await page.route(/\/api\/images\/\d+(\?|$)/, async r => {
    const got = await answered(r); if (!got) return; const { res, body } = got;  // asked as the test ends: nothing to answer
    if (!body) return;
    const frames = [0, 1, 2, 3, 4, 5, 6, 7].map(i => `data:image/svg+xml,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" width="16" height="9"><rect width="16" height="9" fill="hsl(${i * 40} 50% 45%)"/></svg>`)}`);
    await r.fulfill({ response: res, json: { ...body, fps: 8, frame_count: 16, frames } });
  });
  let cut: { start: number; end: number } | null = null;
  await page.route(/\/api\/x\/trim\/videos\/\d+$/, r => { cut = r.request().postDataJSON(); return r.fulfill({ json: { id: 1 } }); });
  await page.goto('/#tab=gallery');
  await cards(page).first().click();
  const panel = page.getByRole('complementary', { name: 'Details' }), video = panel.locator('video');
  const trim = panel.getByRole('button', { name: 'Trim', exact: true }), start = panel.getByRole('slider', { name: 'Keep start' }), end = panel.getByRole('slider', { name: 'Keep end' });
  await expect(start).toHaveAttribute('aria-valuenow', '0');
  await expect(end).toHaveAttribute('aria-valuenow', '15');  // the whole video, until a handle moves
  await expect(trim).toBeDisabled();
  const frame = () => video.evaluate(e => Math.max(0, Math.round((e as HTMLVideoElement).currentTime * 8 - 0.5)));
  // a handle dragged: the video shows the frame it is on
  const s0 = (await start.boundingBox())!, e0 = (await end.boundingBox())!, left = s0.x + s0.width, width = e0.x - left;
  await page.mouse.move(s0.x + s0.width / 2, s0.y + s0.height / 2);
  await page.mouse.down();
  await page.mouse.move(left + width * 3 / 15, s0.y + s0.height / 2, { steps: 5 });
  await page.mouse.up();
  await expect(start).toHaveAttribute('aria-valuenow', '3');
  await expect.poll(frame).toBe(3);
  await expect(trim).toBeEnabled();
  // the end, by keys (Shift: ten frames), then a frame at a time with the buttons
  await end.focus();
  await page.keyboard.press('Shift+ArrowLeft');
  await expect(end).toHaveAttribute('aria-valuenow', '5');
  await panel.getByRole('button', { name: 'Move the end forward one frame' }).click();
  await expect(end).toHaveAttribute('aria-valuenow', '6');
  await expect.poll(frame).toBe(6);
  await expect(panel.getByText('0.50 s of 2.00 s')).toBeVisible();  // what is kept, of the whole
  if (process.env.SHOT) await page.screenshot({ path: '/tmp/trim.png' });
  await panel.getByRole('button', { name: 'Trim', exact: true }).click();
  await expect(page.getByText("The trimmed video took the original's place. The original is kept as its artifact.")).toBeVisible();
  expect(cut).toEqual({ start: 3.5 / 8, end: 6.5 / 8, keep_original: false });  // the middle of the first and the last frame kept; the original not kept in the gallery
  await ctx.close();
});

test('a workflow with more than one prompt: one at a time, by name, in the side panel and in New task', async ({ page }) => {
  await page.route(/\/api\/images\/\d+(\?|$)/, async r => {  // the image's workflow has two passes, each with its prompt
    const got = await answered(r); if (!got) return; const { res, body } = got;
    await r.fulfill({ response: res, json: { ...body, prompts: [{ label: 'First pass', positive: body.positive, negative: body.negative },
      { label: 'Second pass', positive: 'golden hour, film grain', negative: 'dull' }] } });
  });
  await page.route(/\/api\/gen\/template\?/, async r => {
    const got = await answered(r); if (!got) return; const { res, body } = got;
    await r.fulfill({ response: res, json: { ...body, prompt_names: ['First pass', 'Second pass'], settings: [...body.settings,
      { key: 'text:12.text', label: 'Prompt', type: 'text', value: 'golden hour, film grain', prompt: 'Second pass', role: 'positive' },
      { key: 'text:13.text', label: 'Negative', type: 'text', value: 'dull', prompt: 'Second pass', role: 'negative' }] } });
  });
  await page.goto('/#tab=gallery');
  await cards(page).first().click();
  const panel = page.getByRole('complementary', { name: 'Details' });
  await expect(panel.getByText('1 of 2 ·')).toBeVisible();
  await expect(panel.getByText('First pass')).toBeVisible();
  await panel.getByRole('button', { name: 'Next prompt' }).click();
  await expect(panel.getByText('golden hour, film grain')).toBeVisible();
  await expect(panel.getByRole('button', { name: 'Next prompt' })).toBeDisabled();  // the last: no wrap
  await panel.getByRole('button', { name: 'New task...' }).click();
  const win = page.getByRole('dialog');
  await expect(win.getByText('1 of 2 ·')).toBeVisible();
  await expect(win.getByLabel('Second pass: Prompt')).toHaveCount(0);  // the main prompt first; the others one click away
  await win.getByRole('button', { name: 'Next prompt' }).click();
  await expect(win.getByLabel('Second pass: Prompt')).toHaveValue('golden hour, film grain');
  await win.getByLabel('Second pass: Negative').fill('');
  await expect(win.getByLabel('Second pass: Negative')).toHaveValue('');
  await expect(win.getByText('golden hour, film grain')).toHaveCount(0);  // its words are not listed again among the settings
});

test('New task with a template the busy engine could not read yet: it says so, tries again, and opens the template', async ({ page }) => {
  let first = true;
  await page.route(/\/api\/gen\/template\?/, async r => {
    if (first) {  // the engine did not answer in time
      first = false;
      const got = await answered(r); if (!got) return; const { body } = got;
      return r.fulfill({ json: { ...body, problem: 'ComfyUI did not answer in time, so this workflow could not be read.', comfy: { ...body.comfy, ok: false, error: 'ComfyUI is not reachable.' } } });
    }
    return r.fallback();
  });
  await page.goto('/#tab=gallery');
  await cards(page).first().click({ button: 'right' });
  await menu(page).getByText('Convert to video', { exact: true }).hover();
  await menu(page).getByText('Wan...', { exact: true }).click();
  const task = page.getByRole('dialog', { name: 'New task' });
  await expect(task.getByText(/could not be read\. Trying again/)).toBeVisible();
  await expect(task.getByText('Image to video (Wan 2.2, 4 steps)')).toBeVisible({ timeout: 10_000 });  // the template, never the picture's own
});

for (const grouped of [false, true]) test(`the gallery keeps its order through a reload while the attributes are still being read (an update restarting the server)${grouped ? ', grouped' : ''}`, async ({ page }) => {
  const sortBy = page.getByRole('button', { name: 'Sort by' });
  if (grouped) {  // grouped, Custom is offered before the attributes are read: the saved order looked gone at once
    await page.getByLabel('Group by').first().click();
    await page.getByRole('option', { name: 'prompt', exact: true }).click();
  }
  await sortBy.click();
  await menu(page).getByText('Model', { exact: true }).click();
  await expect(sortBy).toHaveText('Model');
  await page.route('**/api/attributes', async r => { await new Promise(f => setTimeout(f, 2000)); await r.continue(); });  // slow to come
  await page.reload();
  await expect(sortBy).toHaveText('Model', { timeout: 10_000 });
  await page.waitForTimeout(2500);  // the attributes read: the order is still the one chosen
  await expect(sortBy).toHaveText('Model');
  await sortBy.click();
  await menu(page).getByText('Generated', { exact: true }).click();
  if (grouped) { await page.getByLabel('Group by').first().click(); await page.getByRole('option', { name: 'none', exact: true }).click(); }
});

test('the attributes slow to come: Ctrl+F works meanwhile, and the cards come whole, with every entry in their menu', async ({ page }) => {
  await page.route('**/api/attributes', async r => { await new Promise(done => setTimeout(done, 1500)); await r.continue(); });
  await page.goto('about:blank'); await page.goto('/');
  const search = page.getByPlaceholder('Search name, prompt, path or #hash');
  await expect(search).toBeVisible();
  await expect(cards(page)).toHaveCount(0);
  await page.keyboard.press('Control+f');
  await expect(search).toBeFocused();
  await cards(page).first().click({ button: 'right' });
  await expect(menu(page).getByText('Attributes...')).toBeVisible();
  await page.keyboard.press('Escape');
});

test('the gallery draws only the cards near the view, and keeps every place while scrolling', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 320 });
  const all = page.locator('[data-gallery] [data-i]'), drawn = page.locator('[data-gallery] [role=option][data-i]');
  await expect(all.first()).toBeVisible();
  const n = await all.count();
  await expect.poll(() => drawn.count()).toBeLessThan(n);  // the far ones are stand-ins
  const view = page.locator('[data-scroll]').first(), height = () => view.evaluate(v => v.scrollHeight);
  const tall = await height();
  await view.evaluate(v => v.scrollTo({ top: v.scrollHeight }));
  await expect(all.last()).toHaveAttribute('role', 'option');  // drawn once near
  await expect(all.first()).not.toHaveAttribute('role', 'option');
  await view.evaluate(v => v.scrollTo({ top: 0 }));
  await expect(all.first()).toHaveAttribute('role', 'option');
  expect(Math.abs(await height() - tall)).toBeLessThan(80);  // the stand-ins were about as tall as the cards
  await page.keyboard.press('Escape');
});

test('Library > Models with an archive folder: archive a model, its row saying it is only in the archive, restore it; Always keep, and the warnings', async ({ page, request }) => {
  await request.post('/api/test/archive?mode=on');
  try {
    await page.goto('/#tab=tools&tool=models');
    await page.getByRole('button', { name: /SDXL/ }).first().click();
    const row = page.locator('tr').filter({ hasText: 'juggernautXL_ragnarok' });
    await expect(row.getByText('4 KB')).toBeVisible();
    await row.getByRole('button', { name: 'Archive' }).click();
    // moved by the server's worker: the model is now only in the archive, in the same list, with a way back
    await expect(row.getByText('Only in the archive folder', { exact: false })).toBeVisible();
    await expect(row).toHaveCount(1);  // one row, wherever the file is
    await expect(row.getByRole('button', { name: 'Archive' })).toHaveCount(0);
    await row.getByRole('button', { name: 'Restore' }).click();
    await expect(row.getByRole('button', { name: 'Archive' })).toBeVisible();
    await expect(row.getByText('Only in the archive folder', { exact: false })).toHaveCount(0);
    // Always keep, and kept models alone over the size limit: the limit cannot be met, and the page says so
    await request.post('/api/test/archive?mode=on&big_gb=2');
    await page.reload();  // (the SDXL group stays open: the page keeps which groups are)
    await expect(page.getByRole('button', { name: /SDXL/ }).first()).toHaveAttribute('aria-expanded', 'true');
    const big = page.locator('tr').filter({ hasText: 'sdxl_base' });
    await expect(big.getByText('2.0 GB')).toBeVisible();
    await request.put('/api/prefs', { data: { key: 'models.builtin.max_gb', value: 1 } });
    await big.getByRole('button', { name: 'Always keep' }).click();
    await expect(big.getByRole('button', { name: 'Always kept' })).toBeVisible();
    await expect(page.getByText('⚠ The built-in folder cannot stay under its max size')).toBeVisible();
    await expect(page.getByText('The models marked Always keep take 2.0 GB in the built-in folder, more than its 1.0 GB max size.')).toBeVisible();
    await big.getByRole('button', { name: 'Always kept' }).click();
    await expect(page.getByText('⚠ The built-in folder cannot stay under its max size')).toHaveCount(0);
    // the archive's drive gone: said at once
    await request.post('/api/test/archive?mode=unreachable');
    await page.reload();
    await expect(page.getByText('⚠ The archive folder cannot be reached')).toBeVisible();
    // the archive's settings: in its own tab, beside the models
    const tab = (name: string) => page.locator('.mantine-SegmentedControl-label', { hasText: new RegExp(`^${name}$`) }).click();
    await tab('Folders');
    await expect(page.getByText('Folder 2', { exact: true }).first()).toBeVisible();  // (its section, and a choice of Downloads go to)
    await expect(page.getByText('Verify stored files in the background', { exact: true })).toBeVisible();
    await expect(page.getByText('Archive models unused for', { exact: true })).toHaveCount(0);  // the size alone decides
    await tab('Denoisers');
    // the file names keep a readable width beside the archive's buttons
    expect((await page.locator('tr').filter({ hasText: 'juggernautXL_ragnarok' }).locator('td').first().boundingBox())!.width).toBeGreaterThan(160);
    // a folder set in Settings that is not the archive's yet: said while it is set, and why it could not be
    await request.post('/api/test/archive?mode=on');
    await page.reload();
    await expect(page.locator('[data-archive-summary]')).toHaveText(/Archive: \/mnt\/archive\/models · \d+ models?, /);
    await request.put('/api/prefs', { data: { key: 'models.folder2.folder', value: '/mnt/elsewhere' } });
    await expect(page.getByText(/Setting folder 2 to \/mnt\/elsewhere \(Archive\)\.|Folder 2 could not be set/)).toBeVisible();
  } finally {
    await request.put('/api/prefs', { data: { key: 'models.builtin.max_gb', value: null } });
    await request.post('/api/test/archive?mode=off');
  }
});

test('the Queue sends one page; Select all, Ctrl+A and a group header ask for every job they take', async ({ page, request }) => {
  await request.put('/api/queue/paused', { data: { paused: true } });  // all ten wait
  await cards(page).first().click({ button: 'right' });
  await menu(page).getByText('New task...').click();
  const dialog = page.getByRole('dialog');
  await dialog.getByRole('button', { name: 'Queue 10 jobs' }).click();
  await expect(page.getByText('10 jobs queued')).toBeVisible();
  await dialog.getByRole('button', { name: 'Close' }).click();
  await page.getByRole('tab', { name: /Queue/ }).click();
  const rows = page.locator('[data-job]'), picked = (n: number) => expect(page.getByText(`${n} selected`)).toBeVisible();
  await expect(rows).toHaveCount(10);
  const q = await (await request.get('/api/queue')).json();
  expect(q.ids).toBeUndefined();  // the list itself: one page
  await rows.first().click();
  await picked(1);
  await page.keyboard.press('Control+a');
  await picked(10);
  await page.keyboard.press('Escape');
  await rows.nth(2).click();
  await rows.nth(6).click({ modifiers: ['Shift'] });
  await picked(5);
  await page.getByRole('button', { name: 'Select all' }).click();
  await picked(10);
  await page.keyboard.press('Escape');
  await page.getByLabel('Group by').click();
  await page.getByRole('option', { name: 'model', exact: true }).click();
  const head = page.locator('tr').filter({ hasText: /\d+ jobs?/ }).first();
  const n = Number((await head.textContent())!.match(/(\d+) jobs?/)![1]);
  await head.click();
  await picked(n);
  await page.getByLabel('Group by').click();
  await page.getByRole('option', { name: 'none', exact: true }).click();
  const ids = (await (await request.get('/api/queue/ids')).json()).ids;
  await request.post('/api/queue/cancel', { data: { ids } });
  await request.put('/api/queue/paused', { data: { paused: false } });
});

test('a filter narrowed or a switch turned off shows at once, before the server answers', async ({ page }) => {
  await page.route(/\/api\/images\?/, async r => { await new Promise(f => setTimeout(f, 4000)); await r.fallback(); });  // a slow server
  const side = page.getByRole('complementary').first(), shown = page.locator('[data-gallery] [data-i]');
  await page.getByLabel('Search model').click();
  await side.getByRole('option', { name: /cyberrealisticXL_v60/ }).click();
  await expect(shown).toHaveCount(12, { timeout: 1500 });  // the cards of the other model gone at once
  await expect(page.locator('section[data-scroll]').first()).not.toHaveAttribute('data-loading', 'true');  // not dimmed: it is what will be listed
  await page.unroute(/\/api\/images\?/);
  await side.getByRole('button', { name: /Remove cyberrealisticXL_v60/ }).click();
  await expect(shown).toHaveCount(28);
});

test('Delete acts on the card shown in the side panel, not on a selection made before', async ({ page, request }) => {
  const shown = (await (await request.get('/api/images', { params: { limit: 2 } })).json()).items.map((x: { id: number }) => x.id);
  await pick(cards(page).nth(0));  // selected
  await expect(page.getByText('1 selected')).toBeVisible();
  await details(cards(page).nth(1));  // another card opened: looked at
  await expect(page.getByRole('complementary', { name: 'Details' })).toBeVisible();
  await page.keyboard.press('Delete');
  await page.getByRole('dialog').getByRole('button', { name: 'Move to trash' }).click();
  await expect(page.getByText('27 images')).toBeVisible();
  const trashed = (await (await request.get('/api/images', { params: { meta: 'trash' } })).json()).items.map((x: { id: number }) => x.id);
  await request.post('/api/images/restore', { data: { ids: trashed } });  // as it was
  expect(trashed).toEqual([shown[1]]);  // the one looked at; the selected one is still here
});

test('the Queue opens on the list as last shown while a slow server reads it again', async ({ page, request }) => {
  await request.put('/api/queue/paused', { data: { paused: true } });
  await cards(page).first().click({ button: 'right' });
  await menu(page).getByText('New task...').click();
  const dialog = page.getByRole('dialog');
  await dialog.getByRole('button', { name: 'Queue 10 jobs' }).click();
  await expect(page.getByText('10 jobs queued')).toBeVisible();
  await dialog.getByRole('button', { name: 'Close' }).click();
  await page.getByRole('tab', { name: /Queue/ }).click();
  const rows = page.locator('[data-job]');
  await expect(rows).toHaveCount(10);
  await page.route(/\/api\/queue\?/, async r => { await new Promise(f => setTimeout(f, 5000)); await r.fallback(); });  // a server just restarted
  await page.reload();
  await expect(rows).toHaveCount(10, { timeout: 3000 });  // at once: as last shown
  await expect(page.locator('[data-old]')).toBeVisible();  // and said to be so
  await expect(page.locator('[data-old]')).toHaveCount(0, { timeout: 10_000 });  // read: as it is now
  await expect(rows).toHaveCount(10);
  await page.unroute(/\/api\/queue\?/);
  const ids = (await (await request.get('/api/queue/ids')).json()).ids;
  await request.post('/api/queue/cancel', { data: { ids } });
  await request.put('/api/queue/paused', { data: { paused: false } });
});

test('a click under the last row of the gallery closes the side panel', async ({ page }) => {
  await page.setViewportSize({ width: 1400, height: 2600 });  // tall: the rows end well before the bottom
  await details(cards(page).first());
  const panel = page.getByRole('complementary', { name: 'Details' });
  await expect(panel).toBeVisible();
  const view = (await page.locator('[data-gallery]').first().locator('xpath=..').boundingBox())!;
  const last = await settledBox(cards(page).last());
  const room = view.y + view.height - (last.y + last.height);  // how much depends on the cards' height, so on the fonts
  expect(room).toBeGreaterThan(60);
  await page.mouse.click(view.x + 60, last.y + last.height + room / 2);  // well under the last row
  await expect(panel).toHaveCount(0);
});

test('the gallery opens on the page as last shown while a slow server reads it again; the images are not asked for after the prompts', async ({ page }) => {
  await expect(cards(page)).toHaveCount(28);
  // a server just restarted: slow to list the images, slower still to list the prompts. The windows below leave room
  // for a page still being built for the browser (a run's first test), and each ends well before the server answers.
  await page.route(/\/api\/images\?/, async r => { await new Promise(f => setTimeout(f, 15_000)); await r.fallback(); });
  await page.route(/\/api\/prompt-nav/, async r => { await new Promise(f => setTimeout(f, 25_000)); await r.fallback(); });
  const asked = page.waitForRequest(/\/api\/images\?/, { timeout: 10_000 });  // beside the prompts, not once they are listed
  await page.reload();
  await expect(cards(page)).toHaveCount(28, { timeout: 10_000 });  // before the server answers: as last shown
  await expect(page.locator('[data-confirming]')).toBeVisible();  // and said to be read again
  await asked;
  await cards(page).first().click({ position: { x: 24, y: 24 } });  // usable meanwhile
  await expect(page.getByRole('complementary', { name: 'Details' })).toBeVisible();
  await expect(page.locator('[data-confirming]')).toHaveCount(0, { timeout: 30_000 });  // read: as it is now
  await expect(cards(page)).toHaveCount(28);
});

test('the status bar shows the machine\'s CPU and memory, kept by what the server says; a setting hides them', async ({ page }) => {
  const cpu = page.getByRole('meter', { name: 'CPU' }), ram = page.getByRole('meter', { name: 'RAM' });
  await expect(cpu).toBeVisible();
  await expect(ram).toHaveAttribute('aria-valuetext', /^\d+(\.\d)?\/\d+(\.\d)? GB$/);
  const said: string[] = [];
  page.on('request', r => { if (/\/api\/machine(\?|$)/.test(r.url())) said.push(r.url()); });
  await expect(cpu).toHaveAttribute('aria-valuetext', /^\d+%$/, { timeout: 8000 });  // the first read has no figure yet: the next comes by itself
  expect(said).toEqual([]);  // said by the server, not asked for again
  try {
    await page.request.put('/api/prefs', { data: { key: 'comfy.machine.load', value: false } });
    await page.reload();
    await expect(page.getByRole('contentinfo', { name: 'Status' }).getByLabel('Disks')).toBeVisible();
    await expect(cpu).toHaveCount(0);
  } finally {
    await page.request.put('/api/prefs', { data: { key: 'comfy.machine.load', value: true } });
  }
});

test('a setting says what it does on its label: on hovering it, and on focusing it with the keyboard', async ({ page }) => {
  await page.goto('/#tab=gallery');
  await openMenu(page, 'Settings');
  const settings = page.getByRole('dialog', { name: 'Settings' });
  await settings.getByRole('tab', { name: 'ComfyUI', exact: true }).click();
  const label = settings.getByText('Look ahead', { exact: true });
  await label.hover();
  await expect(page.getByRole('tooltip')).toHaveText('How far down the queue a free card looks for a job with its model loaded.');
  await page.mouse.move(0, 0);
  await expect(page.getByRole('tooltip')).toHaveCount(0);
  await settings.getByText('Passed over at most', { exact: true }).focus();
  await page.keyboard.press('Tab');
  await page.keyboard.press('Shift+Tab');  // reached with the keyboard
  await expect(page.getByRole('tooltip')).toContainText('How many times a job can be passed over');
});

test('Help shows the documentation: a page from the menu, a link to another page, Back, and search', async ({ page }) => {
  await page.goto('/#tab=help&doc=guide/install');
  await expect(page.getByRole('heading', { level: 1, name: 'Installing and running' })).toBeVisible();
  await page.getByRole('navigation', { name: 'Sections' }).getByRole('button', { name: 'Models', exact: true }).click();
  await expect(page.getByRole('heading', { level: 1, name: 'Models' })).toBeVisible();
  await expect(page).toHaveURL(/doc=guide\/models/);
  await page.goBack();
  await expect(page.getByRole('heading', { level: 1, name: 'Installing and running' })).toBeVisible();
  await page.getByRole('searchbox', { name: 'Search help' }).fill('model folders');
  await page.getByRole('button', { name: /Models › Model folders/ }).click();
  await expect(page.getByRole('heading', { level: 2, name: 'Model folders' })).toBeInViewport();
});

test("a video's card shows its length at the top left, above its stars", async ({ browser }) => {
  const ctx = await browser.newContext({ serviceWorkers: 'block', viewport: { width: 1440, height: 900 } });  // the page's own requests, routed below
  const page = await ctx.newPage();
  await page.route(/\/api\/images\?/, async r => {  // the first card is a video of 65 seconds, the second one of 5 (this library has none)
    const got = await answered(r); if (!got) return; const { res, body } = got;
    if (body.items?.[1]) {
      body.items[0] = { ...body.items[0], path: 'videos/default/long.webm', file: '/long.webm', duration: 65.2 };
      body.items[1] = { ...body.items[1], path: 'videos/default/clip.webm', file: '/clip.webm', duration: 5.06 };
    }
    await r.fulfill({ response: res, json: body });
  });
  await page.goto('/#tab=gallery');
  await expect(cards(page).nth(0).getByLabel('Length')).toHaveText('1:05');
  await expect(cards(page).nth(1).getByLabel('Length')).toHaveText('5 s');
  await expect(cards(page).nth(2).getByLabel('Length')).toHaveCount(0);  // a picture has none
  const box = await cards(page).nth(0).getByLabel('Length').boundingBox(), card = await cards(page).nth(0).boundingBox();
  expect(box!.x - card!.x).toBeLessThan(12);
  expect(box!.y - card!.y).toBeLessThan(12);
});

test('failed jobs are kept and listed by how they failed: queued again, opened as a new task, dismissed', async ({ page }) => {
  const job = (id: string, seed: number) => ({ id, state: 'failed', status: 'error', remake: true, seed, model: 'juggernautXL', size: '1024×1024', positive: 'a cat', finished: 1766400000,
    error: "[Errno 22] Invalid argument: '<none>'\nTraceback (most recent call last):\n  File \"video_types.py\", line 966, in save_to" });
  const groups = [{ error: "[Errno 22] Invalid argument: '<none>'", key: "[Errno 22] Invalid argument: '<none>'", n: 2, tasks: 2, last: 1766400000 },
    { error: 'Allocation on device', key: 'Allocation on device', n: 1, tasks: 1, last: 1766300000 }];
  let state = { total: 3, groups };
  const posts: { url: string; body: Record<string, unknown> }[] = [];
  await page.route(/\/api\/queue\/failed/, r => {
    const u = new URL(r.request().url());
    if (r.request().method() === 'POST') {
      posts.push({ url: u.pathname, body: r.request().postDataJSON() });
      if (u.pathname.endsWith('/ids')) return r.fulfill({ json: { ids: ['f1', 'f2'] } });
      state = { total: 2, groups: groups.slice(0, 1) };
      return r.fulfill({ json: { n: 1 } });
    }
    if (u.pathname.endsWith('/count')) return r.fulfill({ json: { n: state.total } });
    return r.fulfill({ json: { ...state, jobs: u.searchParams.get('error') === groups[0].key ? [job('f1', 7), job('f2', 8)] : [] } });
  });
  await page.reload();
  await page.getByRole('tab', { name: 'Queue' }).click();
  await page.getByRole('button', { name: '3 failed' }).click();
  const win = page.getByRole('dialog', { name: /Failed jobs/ });
  await expect(win.getByText('3 jobs', { exact: true })).toBeVisible();
  await expect(win.getByText("[Errno 22] Invalid argument: '<none>'")).toBeVisible();
  await expect(win.getByText('2 jobs · last at', { exact: false })).toBeVisible();
  // a group's jobs, and a job's error whole
  await win.getByRole('button', { name: 'Jobs' }).first().click();
  await expect(win.getByRole('row', { name: /a cat.*juggernautXL.*7/ })).toBeVisible();
  await win.getByRole('button', { name: 'Error' }).first().click();
  await expect(win.getByText('in save_to', { exact: false })).toBeVisible();
  // the group queued again: gone from the list at once, and the button counts what is left
  await win.locator('div', { hasText: /^Allocation on device/ }).last().locator('xpath=../..').getByRole('button', { name: 'Queue again' }).click();
  await expect(win.getByText('Allocation on device')).toHaveCount(0);
  expect(posts.find(p => p.url.endsWith('/again'))?.body).toMatchObject({ error: groups[1].key, front: false });
  await expect(page.getByText('1 job queued again.')).toBeVisible();
  // a job as a new task: the window opens for that job
  const asked = page.waitForRequest(q => /task=f1|prompt_id=f1|f1/.test(q.url()) && q.url().includes('/api/gen'));
  await win.getByRole('row', { name: /a cat.*7/ }).getByRole('button', { name: 'New task...' }).click();
  await asked;
  await expect(win).toHaveCount(0);
  await expect(page.getByRole('button', { name: '2 failed' })).toBeVisible();
});

test('videos selected are merged from a window: their order by drag or arrows, each shown and trimmed, then one request', async ({ page }) => {
  let ids: number[] = [];
  await page.route(/\/api\/images\?/, async r => {  // the first three cards are videos (this library has none)
    const got = await answered(r); if (!got) return; const { res, body } = got;
    for (const i of [0, 1, 2]) if (body.items?.[i]) body.items[i] = { ...body.items[i], path: `videos/clip ${i}.webm`, file: `/clip${i}.webm`, duration: 2, prompt_alias: null };
    if (body.items?.length >= 3) ids = body.items.slice(0, 3).map((x: { id: number }) => x.id);
    await r.fulfill({ response: res, json: body });
  });
  await page.route(/\/api\/images\/\d+$/, async r => {  // a video's frames, as the server says them
    const got = await answered(r); if (!got) return; const { res, body: d } = got;
    await r.fulfill({ response: res, json: { ...d, fps: 8, frame_count: 16, frames: [] } });
  });
  let sent: { parts: { id: number; start?: number; end?: number }[]; fit: string } | null = null;
  await page.route(/\/api\/x\/merge\/videos$/, r => { sent = r.request().postDataJSON(); return r.fulfill({ json: { id: 1 } }); });
  await reloadList(page);
  await expect(cards(page).first().getByLabel('Video')).toBeVisible();
  for (const i of [0, 1, 2]) await cards(page).nth(i).click({ modifiers: ['Control'] });
  await cards(page).nth(1).click({ button: 'right' });
  await expect(menu(page).getByText(/^Compare/)).toHaveCount(0);  // comparing is of pictures
  await menu(page).getByText('Merge these 3...', { exact: true }).click();
  const win = page.getByRole('dialog', { name: 'Merge videos' });
  const rows = win.getByRole('listitem');
  await expect(rows).toHaveCount(3);
  const names = async () => (await rows.allTextContents()).map(t => /clip (\d)/.exec(t)![1]).join('');
  expect(await names()).toBe('012');
  await rows.nth(2).getByRole('button', { name: 'Move earlier' }).click();  // by its arrows
  expect(await names()).toBe('021');
  await rows.nth(0).dragTo(rows.nth(2), { targetPosition: { x: 40, y: 50 } });  // dragged under the last one
  expect(await names()).toBe('210');
  // the second row shown, and its end moved two frames back on its strip
  await rows.nth(1).getByRole('button', { name: 'Show and trim' }).click();
  await expect(win.getByText('2.00 s', { exact: false }).last()).toBeVisible();
  await win.getByRole('button', { name: 'Move the end back one frame' }).click();
  await win.getByRole('button', { name: 'Move the end back one frame' }).click();
  await expect(rows.nth(1)).toContainText('1.75 s · trimmed');
  await rows.nth(2).getByRole('button', { name: 'Leave out' }).click();
  await expect(rows).toHaveCount(2);
  await expect(rows.nth(0).getByRole('button', { name: 'Leave out' })).toBeDisabled();  // a merge is of two at least
  await win.getByRole('button', { name: 'Merge 2 videos' }).click();
  await expect(win).toHaveCount(0);
  expect(sent).toEqual({ parts: [{ id: ids[2] }, { id: ids[1], start: 0.5 / 8, end: 13.5 / 8 }], fit: 'crop' });
  await expect(page.getByText('2 videos were merged into a new video.', { exact: false })).toBeVisible();
});

test('a window that breaks is reported in a window where it was, saying what broke, with Close and Try again', async ({ page }) => {
  page.removeAllListeners('pageerror');  // the break is the point here
  await page.route(/\/api\/gen\/template\?/, async r => { const got = await answered(r); if (!got) return; const { res, body } = got; await r.fulfill({ response: res, json: { ...body, settings: null } }); });
  await cards(page).first().click({ button: 'right' });
  await menu(page).getByText('New task...').click();
  const report = page.getByRole('dialog', { name: 'New task stopped working' });
  await expect(report.getByText("Cannot read properties of null (reading 'map')")).toBeVisible();
  await expect(report.getByRole('button', { name: 'Try again' })).toBeVisible();
  await report.getByRole('button', { name: 'Close' }).click();
  await expect(page.getByRole('dialog')).toHaveCount(0);
});

test("a template whose nodes the engine lacks: Update the engine for ComfyShelf's, one click, asked first; Queue waits", async ({ browser }) => {
  const ctx = await browser.newContext({ serviceWorkers: 'block', viewport: { width: 1440, height: 900 } });
  const page = await ctx.newPage();
  await page.route(/\/api\/images\?/, async r => {  // the first card is a video (this library has none)
    const got = await answered(r); if (!got) return; const { res, body } = got;
    if (body.items?.[0]) body.items[0] = { ...body.items[0], path: 'videos/default/clip.webm', file: '/clip.webm' };
    await r.fulfill({ response: res, json: body });
  });
  await page.route(/\/api\/apply\/\d+\/settings\?.*extend/, async r => {  // an engine built before Append to video
    const got = await answered(r); if (!got) return; const { res, body } = got;
    await r.fulfill({ response: res, json: { ...body, missing: [{ name: "ComfyShelf's engine nodes: ShelfAppendVideo", url: '', where: 'engine' }] } });
  });
  let applied = 0;
  await page.route(/\/api\/manager\/apply$/, async r => { applied++; await r.fulfill({ json: { ok: true } }); });
  await page.goto('/#tab=gallery');
  await expect(cards(page).first().getByLabel('Video')).toBeVisible();
  await cards(page).first().click({ button: 'right' });
  await menu(page).getByText('Extend', { exact: true }).hover();
  await menu(page).getByText('Wan', { exact: true }).hover();
  await menu(page).getByText('Extend...', { exact: true }).click();
  const dialog = page.getByRole('dialog', { name: /Extend a video/ });
  await expect(dialog.getByText("ComfyShelf's engine nodes: ShelfAppendVideo")).toBeVisible();
  await expect(dialog.getByRole('button', { name: 'Queue', exact: true })).toBeDisabled();
  await dialog.getByRole('button', { name: 'Update the engine' }).click();
  const ask = page.getByRole('dialog', { name: 'Update the engine?' });
  await expect(ask.getByText('Any running job will be cancelled.', { exact: false })).toBeVisible();
  await ask.getByRole('button', { name: 'Update' }).click();
  await expect.poll(() => applied).toBe(1);
  await ctx.close();
});

test('top: jobs picked in the queue order, then sorted over several pages, go to the top in the order sorted', async ({ page, request }) => {
  test.setTimeout(90_000);
  await page.goto('/#tab=gallery');
  const cards = page.locator('[data-gallery] [data-i]');
  await expect(cards.first()).toBeVisible();
  await request.put('/api/queue/paused', { data: { paused: true } });
  await cards.first().click({ button: 'right' });
  await page.getByRole('menu').getByText('New task...').click();
  const dialog = page.getByRole('dialog');
  await dialog.getByRole('textbox', { name: 'How many random seeds' }).fill('130');
  await dialog.getByRole('button', { name: /^Queue \d+ jobs/ }).click();
  await expect(page.getByText(/jobs queued/)).toBeVisible();
  await dialog.getByRole('button', { name: 'Close' }).click();
  await page.getByRole('tab', { name: /^Queue/ }).click();
  const rows = page.locator('tr[data-job]');
  await expect(rows.nth(99)).toBeAttached();
  const line = (await (await request.get('/api/queue/ids')).json()).ids as string[];
  expect(line.length).toBeGreaterThan(100);
  // the first ten in line, the first job included
  for (const [i, id] of line.slice(0, 10).entries()) await page.locator(`tr[data-id="${id}"]`).click({ modifiers: i ? ['Control'] : [] });
  await expect(page.locator('tr[data-job][aria-selected="true"]')).toHaveCount(10);
  await page.getByRole('columnheader', { name: /Seed/ }).click();
  await expect(page.getByRole('columnheader', { name: /Seed/ })).toContainText('▴');
  const picked = new Set(line.slice(0, 10));
  const bySeed = ((await (await request.get('/api/queue/ids?sort=seed')).json()).ids as string[]).filter(i => picked.has(i));
  expect(bySeed).not.toEqual(line.slice(0, 10));
  await page.getByRole('toolbar', { name: 'Selection' }).getByRole('button', { name: 'Top' }).click();
  await expect(page.getByText('10 jobs moved.')).toBeVisible();
  await expect.poll(async () => ((await (await request.get('/api/queue/ids')).json()).ids as string[]).slice(0, 10)).toEqual(bySeed);
  // the queue as the next test expects it
  await request.post('/api/queue/cancel', { data: { ids: (await (await request.get('/api/queue/ids')).json()).ids } });
  await request.put('/api/queue/paused', { data: { paused: false } });
});

test('gallery tabs: a new one is a copy, shown arriving; each keeps its own search and order; Back returns to the tab before', async ({ page }) => {
  const strip = page.getByRole('tablist', { name: 'Gallery tabs' });
  const tabs = strip.getByRole('tab');
  const search = page.getByPlaceholder('Search name, prompt, path or #hash');
  const direction = page.getByRole('button', { name: /^Sort direction/ });
  await expect(tabs).toHaveCount(1);
  await expect(strip.getByRole('button', { name: /^Close/ })).toHaveCount(0);  // the last tab is not closed
  const all = await cards(page).count();
  await pick(cards(page).first());
  await expect(page.getByText('1 selected')).toBeVisible();
  // a new tab: the same list, nothing selected, and the tab itself seen arriving
  await strip.getByRole('button', { name: 'New tab (Alt+N)' }).click();
  await expect(tabs).toHaveCount(2);
  await expect(tabs.nth(1)).toHaveAttribute('aria-selected', 'true');
  await expect(tabs.nth(1)).toHaveAttribute('data-fresh', 'true');
  await expect(tabs.nth(1)).not.toHaveAttribute('data-fresh', 'true');  // for a moment
  await expect(cards(page)).toHaveCount(all);
  await expect(page.getByText('1 selected')).toBeHidden();
  // its own search and order
  await search.fill('zzz-no-image-says-this');
  await expect(cards(page)).toHaveCount(0);
  await expect(tabs.nth(1)).toHaveText(/zzz-no-image-says-this/);
  await direction.click();
  await expect(direction).toHaveAccessibleName('Sort direction: Ascending');
  // the first tab is as it was left
  await tabs.nth(0).click();
  await expect(tabs.nth(0)).toHaveAttribute('aria-selected', 'true');
  await expect(search).toHaveValue('');
  await expect(direction).toHaveAccessibleName('Sort direction: Descending');
  await expect(cards(page)).toHaveCount(all);
  // the browser's Back: the tab before, with what it showed
  await page.goBack();
  await expect(tabs.nth(1)).toHaveAttribute('aria-selected', 'true');
  await expect(search).toHaveValue('zzz-no-image-says-this');
  await expect(direction).toHaveAccessibleName('Sort direction: Ascending');
  // kept over a reload
  await page.reload();
  await expect(tabs).toHaveCount(2);
  await expect(tabs.nth(1)).toHaveAttribute('aria-selected', 'true');
  await expect(search).toHaveValue('zzz-no-image-says-this');
  // Alt+N makes one too; closed, the tab beside it opens
  await page.locator('body').click({ position: { x: 5, y: 300 } });
  await page.keyboard.press('Alt+n');
  await expect(tabs).toHaveCount(3);
  await tabs.nth(2).getByRole('button', { name: /^Close/ }).click();
  await tabs.nth(1).getByRole('button', { name: /^Close/ }).click();
  await expect(tabs).toHaveCount(1);
  await expect(search).toHaveValue('');
  await expect(cards(page)).toHaveCount(all);
});

test('a New task window put aside comes back from its pill as it was left, beside another one', async ({ page }) => {
  await page.goto('/#tab=gallery');
  await cards(page).first().click({ button: 'right' });
  await menu(page).getByText('New task...').click();
  const task = page.getByRole('dialog', { name: 'New task' });
  const field = task.getByLabel('Prompt', { exact: true });
  await field.fill('a lighthouse at dusk, put aside');
  await task.getByRole('button', { name: 'Put aside' }).click();
  await expect(task).toHaveCount(0);
  const aside = page.getByRole('region', { name: 'Put aside' });
  await expect(aside.getByRole('button', { name: /^New task/ })).toHaveCount(1);
  // put aside, the window takes no keys: Esc is the page's (it closes the side panel, asking nothing about the task),
  // and Ctrl+Enter queues nothing
  const panel = page.getByRole('complementary', { name: 'Details' });
  await details(cards(page).first());
  await expect(panel).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(panel).toHaveCount(0);
  await expect(page.getByRole('dialog', { name: 'Discard your changes?' })).toHaveCount(0);
  const queued = async () => (await (await page.request.get('/api/queue')).json()).total as number;
  const before = await queued();
  await page.keyboard.press('Control+Enter');
  await page.keyboard.press('Shift+Enter');
  await page.keyboard.press('Escape');
  await expect(page.getByRole('dialog', { name: 'Discard your changes?' })).toHaveCount(0);
  expect(await queued()).toBe(before);
  await expect(aside.getByRole('button', { name: /^New task/ })).toHaveCount(1);
  // another New task meanwhile: a window of its own
  await cards(page).nth(1).click({ button: 'right' });
  await menu(page).getByText('New task...').click();
  await expect(field).not.toHaveValue('a lighthouse at dusk, put aside');
  await field.fill('the second one');
  // the first one back: the one shown goes aside in its place
  await aside.getByRole('button', { name: /^New task/ }).click();
  // one window left, and it is the first one (the second fades out on its way aside)
  await expect.poll(() => field.evaluateAll(els => els.map(e => (e as HTMLTextAreaElement).value))).toEqual(['a lighthouse at dusk, put aside']);
  await expect(task).toHaveCount(1);
  await expect(aside.getByRole('button', { name: /^New task/ })).toHaveCount(1);
  await page.keyboard.press('Escape');  // changes made: asked first
  await page.getByRole('dialog', { name: 'Discard your changes?' }).getByRole('button', { name: 'Discard' }).click();
  await expect(task).toHaveCount(0);
  // the second one, closed from its pill: asked first too, as its changes would be lost
  await aside.getByRole('button', { name: 'Close New task' }).click();
  await page.getByRole('dialog', { name: 'Discard your changes?' }).getByRole('button', { name: 'Discard' }).click();
  await expect(aside).toHaveCount(0);
});

test('task windows are still there, as they were left, when the browser reads the page again', async ({ page }) => {
  // a browser unloads a tab in the background, and reads it again when its user is back: the windows were gone
  await page.goto('/#tab=gallery');
  const pills = page.getByRole('region', { name: 'Put aside' }), task = page.getByRole('dialog', { name: 'New task' });
  const field = task.getByLabel('Prompt', { exact: true });
  await cards(page).first().click({ button: 'right' });
  await menu(page).getByText('New task...').click();
  await field.fill('a lighthouse kept');
  await task.getByRole('textbox', { name: 'Width' }).fill('640');
  await task.getByRole('button', { name: 'Put aside' }).click();
  // Enhance, changed and not put aside: kept too
  await cards(page).first().click({ button: 'right' });
  await menu(page).getByText('Enhance', { exact: true }).hover();
  await menu(page).getByText('Face...', { exact: true }).click();
  const enhance = page.getByRole('dialog', { name: /^Enhance/ });
  await enhance.getByRole('textbox', { name: 'Add to prompt' }).fill('freckles');
  await page.reload();
  await expect(pills.getByRole('button', { name: /^(New task|Enhance)/ })).toHaveCount(2);
  await pills.getByRole('button', { name: /^New task/ }).click();
  await expect(field).toHaveValue('a lighthouse kept');
  await expect(task.getByRole('textbox', { name: 'Width' })).toHaveValue('640');
  await page.keyboard.press('Escape');  // its changes are still changes: asked first
  await page.getByRole('dialog', { name: 'Discard your changes?' }).getByRole('button', { name: 'Discard' }).click();
  await pills.getByRole('button', { name: /^Enhance/ }).click();
  await expect(enhance.getByRole('textbox', { name: 'Add to prompt' })).toHaveValue('freckles');
  await enhance.getByRole('button', { name: 'Close' }).last().click();
  await page.getByRole('dialog', { name: 'Discard your changes?' }).getByRole('button', { name: 'Discard' }).click();
  await page.reload();
  await expect(cards(page).first()).toBeVisible();
  await expect(pills).toHaveCount(0);  // closed: gone for good
});

test('a prompt being written: its task put aside, the pill says when the prompt is ready, and it comes back with it', async ({ page, request }) => {
  const all = async () => { const q = await (await request.get('/api/queue')).json(); return [...q.running.map((j: { id: string }) => j.id), ...(await (await request.get('/api/queue/ids')).json()).ids]; };
  await request.post('/api/queue/cancel', { data: { ids: await all() } });
  await request.put('/api/queue/paused', { data: { paused: false } });
  await request.post('/api/test/engine?paused=true');  // the engine busy: the rewrite waits
  try {
    await page.goto('/#tab=gallery');
    await cards(page).first().click({ button: 'right' });
    await menu(page).getByText('New task...').click();
    const task = page.getByRole('dialog', { name: 'New task' });
    await task.getByRole('button', { name: 'Apply', exact: true }).click();  // Start from: Rewrite...
    const helper = page.getByRole('dialog', { name: 'Rewrite the prompt' });
    await helper.getByLabel('Your words').fill('un faro al atardecer');
    await helper.getByRole('button', { name: 'Rewrite', exact: true }).click();
    await helper.getByRole('button', { name: 'Put aside' }).click();  // the task with it
    await expect(helper).toHaveCount(0);
    await expect(task).toHaveCount(0);
    const pill = page.getByRole('region', { name: 'Put aside' });
    await expect(pill.getByText('Writing the prompt…')).toBeVisible();
    await request.post('/api/test/engine?paused=false&seconds=0.2');
    await expect(pill.getByText('Prompt ready')).toBeVisible({ timeout: 15_000 });
    await pill.getByRole('button', { name: /^New task/ }).click();
    await expect(helper.getByLabel('Rewritten prompt')).toHaveValue('Rewritten: un faro al atardecer');
    await helper.getByRole('button', { name: 'Use' }).click();
    await expect(task.getByLabel('Prompt', { exact: true })).toHaveValue('Rewritten: un faro al atardecer');
    await expect(pill).toHaveCount(0);
  } finally {
    await request.post('/api/test/engine?paused=true');
  }
});

test('Select all takes the page; everything listed is offered, read from the server only when something is done with it', async ({ page }) => {
  // pages of a few rows: the gallery grouped, each page as few rows and images as the server allows
  // (the page's own requests: settings are each user's)
  await page.request.put('/api/prefs', { data: { key: 'gallery.pages.min_rows', value: 1 } });
  await page.request.put('/api/prefs', { data: { key: 'gallery.pages.min_images', value: 1 } });
  try {
    await page.goto('/#tab=gallery');
    await page.reload();  // (the settings are read once, when the page loads)
    await page.getByLabel('Group by').first().click();
    await page.getByRole('option', { name: 'prompt', exact: true }).click();
    const total = (await (await page.request.get('/api/images', { params: { limit: '1', meta: 'with' } })).json()).total as number;
    await expect(cards(page).first()).toBeVisible();  // (the page regrouped, and its cards there again: none for a moment is fewer than all too)
    await expect.poll(() => cards(page).count()).toBeLessThan(total);
    const onPage = await cards(page).count();
    await cards(page).first().click({ modifiers: ['Control'] });
    const bar = page.getByRole('toolbar', { name: 'Selection' });
    await bar.getByRole('button', { name: 'Select all', exact: true }).click();
    await expect(bar.getByText(`${onPage} selected`)).toBeVisible();
    await expect(bar.getByText(`All ${onPage} on this page are selected.`)).toBeVisible();
    let read = 0;
    page.on('request', r => { if (/\/api\/images\?/.test(r.url()) && r.url().includes('limit=1000')) read++; });
    await bar.getByRole('button', { name: `Select all ${total}` }).click();
    await expect(bar.getByText(`All ${total} selected`)).toBeVisible();
    await expect(bar.getByText(`All ${total} images are selected.`)).toBeVisible();
    expect(read).toBe(0);  // nothing read yet
    // something done with them: every one of them, read first
    await cards(page).first().click({ button: 'right' });
    await expect(menu(page).getByText(`Inspect ${total} images...`)).toBeVisible();
    expect(read).toBe(1);
    await page.keyboard.press('Escape');
    // one image taken out: everything else stays selected (it went back to this page alone, silently)
    await cards(page).nth(1).click({ modifiers: ['Control'] });
    await expect(bar.getByText(`${total - 1} of ${total} images are selected.`)).toBeVisible();
    await expect(bar.getByText(`${total - 1} selected`)).toBeVisible();
    await expect(cards(page).nth(1)).toHaveAttribute('aria-selected', 'false');
    await cards(page).first().click({ button: 'right' });
    await expect(menu(page).getByText(`Inspect ${total - 1} images...`)).toBeVisible();  // what is done takes all but that one
    await page.keyboard.press('Escape');
    // another page (what is on the page changed, as when an image has just been made): its cards are selected too,
    // and coming back, the one taken out still is not
    await page.getByRole('button', { name: 'Next page' }).first().click();
    await expect(bar.getByText(`${total - 1} of ${total} images are selected.`)).toBeVisible();
    await expect(cards(page).first()).toHaveAttribute('aria-selected', 'true');
    await page.getByRole('button', { name: 'Previous page' }).first().click();
    await expect(cards(page).nth(1)).toHaveAttribute('aria-selected', 'false');
    await expect(cards(page).first()).toHaveAttribute('aria-selected', 'true');
    // put back: all of them again
    await cards(page).nth(1).click({ modifiers: ['Control'] });
    await expect(bar.getByText(`All ${total} images are selected.`)).toBeVisible();
    // back to this page only
    await bar.getByRole('button', { name: 'Select this page only' }).click();
    await expect(bar.getByText(`${onPage} selected`)).toBeVisible();
  } finally {
    await page.request.put('/api/prefs', { data: { key: 'gallery.pages.min_rows', value: null } });
    await page.request.put('/api/prefs', { data: { key: 'gallery.pages.min_images', value: null } });
    await page.getByLabel('Group by').first().click();  // the gallery as the next test expects it: not grouped
    await page.getByRole('option', { name: 'none', exact: true }).click();
  }
});

test('the arrows cross pages: → past a page\'s last card is the next page\'s first, and ← from there is back on the last', async ({ page }) => {
  await page.request.put('/api/prefs', { data: { key: 'gallery.pages.min_rows', value: 1 } });
  await page.request.put('/api/prefs', { data: { key: 'gallery.pages.min_images', value: 1 } });
  try {
    await page.goto('/#tab=gallery');
    await page.reload();
    await page.getByLabel('Group by').first().click();
    await page.getByRole('option', { name: 'prompt', exact: true }).click();
    const total = (await (await page.request.get('/api/images', { params: { limit: '1', meta: 'with' } })).json()).total as number;
    await expect.poll(() => cards(page).count()).toBeLessThan(total);
    const label = (n: 'first' | 'last') => cards(page)[n]().getAttribute('aria-label');
    const lastOfFirst = await label('last');
    await details(cards(page).last());                                   // the side panel on the page's last card
    await expect(page.getByRole('button', { name: 'Previous page' }).first()).toBeDisabled();
    await page.keyboard.press('ArrowRight');
    await expect(page.getByRole('button', { name: 'Previous page' }).first()).toBeEnabled();   // the next page
    await expect(cards(page).first()).toHaveAttribute('data-current', 'true');                 // on its first card
    expect(await label('first')).not.toBe(lastOfFirst);
    await page.keyboard.press('ArrowLeft');
    await expect(page.getByRole('button', { name: 'Previous page' }).first()).toBeDisabled();  // back
    await expect(cards(page).last()).toHaveAttribute('data-current', 'true');                  // on its last card
    expect(await label('last')).toBe(lastOfFirst);
    await page.keyboard.press('Home');
    await cards(page).first().click();
    await page.keyboard.press('ArrowLeft');                              // before the very first: nowhere to go
    await expect(cards(page).first()).toHaveAttribute('data-current', 'true');
    await expect(page.getByRole('button', { name: 'Previous page' }).first()).toBeDisabled();
  } finally {
    await page.keyboard.press('Escape');  // the side panel shut: the toolbar is whole again
    await page.request.put('/api/prefs', { data: { key: 'gallery.pages.min_rows', value: null } });
    await page.request.put('/api/prefs', { data: { key: 'gallery.pages.min_images', value: null } });
    await page.getByLabel('Group by').first().click();
    await page.getByRole('option', { name: 'none', exact: true }).click();
  }
});

test('the gallery scrolled: what a card puts on itself (its stars, its marks) goes under the toolbar, never over it', async ({ page, request }) => {
  const ids = (await (await request.get('/api/images', { params: { limit: 200 } })).json()).items.map((i: { id: number }) => i.id);
  await request.post('/api/images/rate', { data: { ids, stars: 3 } });
  await page.reload();
  await expect(cards(page).first()).toBeVisible();
  // the toolbar stays in place over the cards as they scroll: it is above everything in the cards' own layer (what
  // floats over the whole page, a preview held open, is fixed and not the cards' layer). A mark on a card takes no
  // clicks, so what is on top is told from the layers themselves
  const layers = await page.evaluate(() => {
    const z = (el: Element) => Number(getComputedStyle(el).zIndex) || 0;
    const inCards = [...document.querySelectorAll('[data-gallery] *')].filter(el => getComputedStyle(el).position !== 'fixed' && getComputedStyle(el).position !== 'static');
    return { toolbar: z(document.querySelector('[data-gallery-view] [class*=tools]')!), cards: Math.max(0, ...inCards.map(z)), marks: inCards.filter(el => z(el) > 0).length };
  });
  expect(layers.marks).toBeGreaterThan(0);  // (the stars are there)
  expect(layers.toolbar).toBeGreaterThan(layers.cards);
  await request.post('/api/images/rate', { data: { ids, stars: 0 } });
});

test('a double click on a card: the picture over the whole screen at once, and back to the gallery; in the side panel, over the whole screen and back to the panel', async ({ page }) => {
  await page.goto('/');
  const card = cards(page).first(), panel = page.getByRole('complementary', { name: 'Details' }), exit = page.getByRole('button', { name: 'Exit full screen', exact: true }).last();
  await card.dblclick({ position: { x: 24, y: 24 } });
  await expect(exit).toBeVisible();
  await page.keyboard.press('Escape');  // one Esc: the gallery, with no side panel between
  await expect(panel).toHaveCount(0);
  await card.dblclick({ position: { x: 24, y: 24 } });
  await expect(exit).toBeVisible();
  await panel.locator('[data-viewer]').dblclick({ position: { x: 200, y: 200 } });  // and a double click there
  await expect(panel).toHaveCount(0);
  await card.click({ position: { x: 24, y: 24 } });  // from the side panel: back to the panel
  await expect(panel).toBeVisible();
  await panel.locator('[data-viewer]').dblclick({ position: { x: 100, y: 100 } });
  await expect(exit).toBeVisible();
  await expect(page.getByRole('dialog', { name: /New task/ })).toHaveCount(0);  // (a double click no longer starts a task)
  await panel.locator('[data-viewer]').dblclick({ position: { x: 200, y: 200 } });
  await expect(exit).toHaveCount(0);
  await expect(panel).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(panel).toHaveCount(0);
});
