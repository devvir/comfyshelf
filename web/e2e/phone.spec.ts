// A phone: the tabs along the bottom, the filters as a sheet, Select mode and a long press in place of
// Ctrl+click and right-click, the side panel and windows filling the screen, the canvas held back.
import { devices } from '@playwright/test';
import { expect, test, menu } from './fixtures';

test.use({ ...devices['iPhone 13'], defaultBrowserType: 'chromium' });

// a job left running by an earlier test opens the live preview, which covers most of a phone's screen: put away
test.beforeEach(async ({ page }) => {
  await page.addLocatorHandler(page.getByLabel('Live preview'), () => page.getByRole('button', { name: 'Minimise preview' }).click());
});

test('the gallery on a phone: tab bar, filters sheet, Select mode, a long press, the side panel', async ({ page }) => {
  await page.goto('/');
  const bar = page.getByRole('tablist', { name: 'Tabs', exact: true });
  await expect(bar).toBeVisible();
  await bar.getByRole('tab', { name: 'Gallery' }).click();
  await expect(page.getByRole('button', { name: /^Filters/ })).toBeVisible();
  await page.getByRole('button', { name: /^Filters/ }).click();  // the sheet
  const sheet = page.getByRole('dialog');
  await expect(sheet.getByPlaceholder('Search name, prompt, path or #hash')).toBeVisible();
  await sheet.getByPlaceholder('Search name, prompt, path or #hash').fill('photo');
  await page.keyboard.press('Enter');
  if (await sheet.isVisible()) await sheet.getByRole('button', { name: 'Close' }).click();
  await expect(page.getByRole('button', { name: 'Filters (1)' })).toBeVisible();
  await expect(page.locator('[data-i]').first()).toBeVisible();
  await page.getByRole('button', { name: 'Select' }).click();  // a tap picks
  await page.locator('[data-i]').nth(0).tap();
  await page.locator('[data-i]').nth(1).tap();
  await expect(page.getByRole('toolbar', { name: 'Selection' })).toContainText('2 selected');
  await page.getByRole('button', { name: 'Clear selection' }).click();
  await page.getByRole('button', { name: 'Select' }).click();
  await page.locator('[data-i]').nth(2).dispatchEvent('pointerdown', { pointerType: 'touch', isPrimary: true, clientX: 100, clientY: 500 });  // a long press: the menu
  await expect(page.getByRole('menuitem', { name: 'New task...' })).toBeVisible();
  await page.keyboard.press('Escape');
  await page.locator('[data-i]').first().tap();  // the side panel fills the screen
  const panel = page.getByRole('complementary', { name: 'Details' });
  await expect(panel).toBeVisible();
  expect((await panel.boundingBox())!.width).toBe(390);
  // the picture's zoom bar and the panel's own buttons do not cover each other
  const close = (await panel.getByRole('button', { name: 'Close' }).boundingBox())!, zbar = (await panel.locator('[data-ztools]').boundingBox())!;
  expect(zbar.y >= close.y + close.height || zbar.y + zbar.height <= close.y || zbar.x >= close.x + close.width).toBe(true);
  // a selection's bar stays under the panel, which fills the screen
  const selBar = page.getByRole('toolbar', { name: 'Selection' });
  if (await selBar.count()) expect(await selBar.evaluate(el => { const r = el.getBoundingClientRect(); return document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2)?.closest('[role="toolbar"]') === el; })).toBe(false);
  // a finger swept left across the picture: the next image; right: back
  const cdp = await page.context().newCDPSession(page);
  const drag = async (x0: number, y0: number, x1: number, y1: number) => {
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: x0, y: y0 }] });
    for (let i = 1; i <= 5; i++) await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: x0 + (x1 - x0) * i / 5, y: y0 + (y1 - y0) * i / 5 }] });
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  };
  const shown = () => panel.locator('img[data-main]').getAttribute('src');
  const first = await shown();
  // dragged part of the way: the next image shows beside this one; brought back and let go: this one stays
  const touch = (type: 'touchStart' | 'touchMove' | 'touchEnd', x?: number) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: x == null ? [] : [{ x, y: 200 }] });
  await touch('touchStart', 300); await touch('touchMove', 270); await touch('touchMove', 220);
  await expect(panel.locator('[data-side="right"] img')).toBeVisible();
  await page.waitForTimeout(400);  // slowly: not a flick
  await touch('touchMove', 290); await touch('touchEnd');
  await expect(panel.locator('[data-side]')).toHaveCount(0);
  expect(await shown()).toBe(first);
  // once let go, the layer over the picture holds the incoming image and nothing else, until it is gone
  await page.evaluate(() => {
    const seen = ((window as unknown as { seen: string[] }).seen = []);
    const look = () => {
      const img = document.querySelector('[data-slide="settle"] [data-side] img, [data-slide="fade"] [data-side] img');
      const src = img?.getAttribute('src');
      if (src && !seen.includes(src)) seen.push(src);
      requestAnimationFrame(look);
    };
    look();
  });
  await drag(300, 200, 80, 210);
  await expect.poll(shown).not.toBe(first);
  const second = await shown();
  await page.waitForTimeout(600);
  expect(await page.evaluate(() => (window as unknown as { seen: string[] }).seen)).toEqual([second]);
  await drag(80, 200, 300, 210);
  await expect.poll(shown).toBe(first);
  // two swipes with no pause between them: both count, and the one swept away never shows again on the way
  await drag(300, 200, 80, 210); await drag(300, 200, 80, 210);
  await expect.poll(shown).not.toBe(first);
  await expect.poll(shown).not.toBe(second);
  await drag(80, 200, 300, 210); await drag(80, 200, 300, 210);
  await expect.poll(shown).toBe(first);
  // zoomed in: a finger pans the picture; pulled on past its edge, the next image comes, whole
  await panel.getByRole('button', { name: 'Zoom in' }).click();
  await panel.getByRole('button', { name: 'Zoom in' }).click();  // wider than the screen: room to pan
  await expect(panel.getByText(/^2\.[23]×$/)).toBeVisible();
  const at = () => panel.locator('img[data-main]').evaluate(e => Math.round(e.getBoundingClientRect().left));
  const idOf = (src: string | null) => src?.match(/\/(\d+)\?/)?.[1], which = async () => idOf(await shown());  // zoomed in, the picture is the whole file
  const x0 = await at();
  await drag(220, 200, 190, 205);
  expect(await at()).toBe(x0 - 30);  // moved with the finger, and stays there
  await expect(panel.locator('[data-slide]')).toHaveCount(0);
  expect(await which()).toBe(idOf(first));
  await expect(panel.getByText(/^2\.[23]×$/)).toBeVisible();
  await drag(360, 200, 20, 205);
  await expect.poll(which).not.toBe(idOf(first));
  await expect(panel.getByText('1×', { exact: true })).toBeVisible();
  await drag(80, 200, 300, 210);
  await expect.poll(shown).toBe(first);
  // the bar between the picture and its details, dragged: the picture takes less of the screen
  const grip = panel.getByRole('separator', { name: 'Resize details' });
  const y0 = (await grip.boundingBox())!.y + 8;
  await drag(195, y0, 195, y0 - 150);
  await expect.poll(async () => Math.round((await grip.boundingBox())!.y + 8)).toBeLessThan(y0 - 120);
  // a double tap: the picture alone, the whole screen (no buttons, no details); swiped, the next; a double tap again: all back
  const pic = panel.locator('img[data-main]');
  await pic.dblclick();
  await expect(panel.getByRole('button', { name: 'Close' })).toHaveCount(0);
  await expect(grip).toBeHidden();
  await expect(panel.getByRole('button', { name: 'Zoom in' })).toHaveCount(0);
  await drag(300, 200, 80, 210);
  await expect.poll(shown).not.toBe(first);
  await pic.dblclick();
  await expect(panel.getByRole('button', { name: 'Close' })).toBeVisible();
  // a pinch in on the picture at its natural size: the picture alone too
  const two = (g: number) => [{ x: 195 - g / 2, y: 200, id: 1 }, { x: 195 + g / 2, y: 200, id: 2 }];
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: two(240) });
  for (const g of [200, 150, 100]) await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: two(g) });
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  await expect(panel.getByRole('button', { name: 'Close' })).toHaveCount(0);
  await pic.dblclick();
  await panel.getByRole('button', { name: 'Close' }).click();
  await expect(panel).toHaveCount(0);
  await bar.getByRole('tab', { name: 'Canvas' }).click();  // held back
  await expect(page.getByText('The canvas needs a large screen')).toBeVisible();
  await page.getByRole('button', { name: 'Open the canvas anyway' }).click();
  await expect(page.getByText('Empty workflow')).toBeVisible();
  await menu(page, 'Settings');  // windows fill the screen
  const win = page.getByRole('dialog');
  await expect(win).toBeVisible();
  expect((await win.boundingBox())!.width).toBe(390);
});

test('the queue on a phone: the running job and the list fit the screen; the rest is in a job\'s details', async ({ page }) => {
  const its = (await (await page.request.get('/api/images?meta=with&limit=1')).json()).items;
  await page.request.post('/api/gen/submit', { data: { image_id: its[0].id, seed_mode: 'list', seed_spec: '701-704' } });
  await page.goto('/');
  await page.getByRole('tablist', { name: 'Tabs', exact: true }).getByRole('tab', { name: /Queue/ }).click();
  const rows = page.locator('tr[data-job]');
  await expect(rows.first()).toBeVisible();
  const width = page.viewportSize()!.width;
  expect(await page.evaluate(() => Math.max(...[...document.querySelectorAll('table, [draggable]')].map(e => e.getBoundingClientRect().right)))).toBeLessThanOrEqual(width);
  await expect(page.getByRole('columnheader', { name: 'Hash' })).toBeHidden();
  await expect(page.getByRole('columnheader', { name: 'Starts' })).toBeVisible();
  await page.locator('[data-run]').first().getByRole('button', { name: 'Show details' }).tap();  // the running job is one line until it is opened
  await expect(page.getByRole('button', { name: 'Cancel', exact: true }).first()).toBeVisible();
  const cancel = await page.getByRole('button', { name: 'Cancel', exact: true }).first().boundingBox();  // the running job's: whole, not cut
  expect(cancel!.x + cancel!.width).toBeLessThanOrEqual(width);
  expect(cancel!.width).toBeGreaterThan(50);
  if (await page.getByRole('button', { name: 'Minimise preview' }).isVisible()) await page.getByRole('button', { name: 'Minimise preview' }).click();
  await page.locator('[data-run]').first().getByRole('button', { name: 'Hide details' }).tap();
  await rows.first().getByRole('button', { name: 'Details', exact: true }).click();
  await expect(page.locator('table').getByText(/seed \d+/).first()).toBeVisible();
  // Select mode: a tap picks a job, another adds it; the bar acts on them all. Left, nothing is picked
  await rows.nth(0).tap(); await rows.nth(1).tap();
  await expect(page.locator('tr[data-job][aria-selected="true"]')).toHaveCount(1);
  // one job tapped: the bar starts a new task from it
  const bar = page.getByRole('toolbar', { name: 'Selection' });
  await bar.getByRole('button', { name: 'New task...' }).click();
  await expect(page.getByRole('dialog', { name: 'New task' })).toBeVisible();
  await page.getByRole('dialog', { name: 'New task' }).getByRole('button', { name: 'Close' }).click();
  // a finger held on a job and lifted where it is: its menu (what a right click shows). Held and moved, it carries the
  // job to another place in the queue instead, so the menu waits for the finger to lift
  const box = (await rows.nth(2).boundingBox())!, at = { pointerType: 'touch', isPrimary: true, pointerId: 7, clientX: box.x + 60, clientY: box.y + 10 };
  await rows.nth(2).dispatchEvent('pointerdown', at);
  await page.waitForTimeout(650);
  await expect(page.getByRole('menuitem', { name: 'New task...' })).toHaveCount(0);
  await rows.nth(2).dispatchEvent('pointerup', at);
  await expect(page.getByRole('menuitem', { name: 'New task...' })).toBeVisible();
  await page.keyboard.press('Escape');
  await page.waitForTimeout(400);  // (the lift that ended the press is not a tap, nor is what follows it at once)
  await rows.nth(1).tap();
  await page.getByRole('button', { name: 'Select', exact: true }).click();
  await rows.nth(0).tap();
  await expect(page.locator('tr[data-job][aria-selected="true"]')).toHaveCount(2);
  await expect(page.getByRole('toolbar', { name: 'Selection' })).toContainText('2 selected');
  await rows.nth(0).tap();
  await expect(page.locator('tr[data-job][aria-selected="true"]')).toHaveCount(1);
  await page.getByRole('button', { name: 'Select', exact: true }).click();
  await expect(page.locator('tr[data-job][aria-selected="true"]')).toHaveCount(0);
});

test('the gallery on a phone: full screen (one image per screen), filters picked by taps, the compare table\'s row names', async ({ page }) => {
  await page.goto('/?tab=gallery');
  const cards = page.locator('[data-gallery] [data-i]');
  await expect(cards.first()).toBeVisible();
  // full screen: the images alone, one per screen; swiped up, the next; a pinch in goes back
  await page.getByRole('button', { name: 'Full screen' }).click();
  const full = page.getByRole('dialog', { name: 'Full screen' });
  await expect(full).toBeVisible();
  await expect(full.locator('[data-id] img').first()).toBeVisible();
  expect((await full.locator('[data-id]').first().boundingBox())!.height).toBe(page.viewportSize()!.height);  // a screen each
  await full.locator('[data-id]').nth(1).scrollIntoViewIfNeeded();
  const cdp = await page.context().newCDPSession(page);
  const two = (gap: number) => [{ x: 195 - gap / 2, y: 400, id: 1 }, { x: 195 + gap / 2, y: 400, id: 2 }];
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: two(240) });
  for (const g of [200, 150, 100]) await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: two(g) });
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  await expect(full).toHaveCount(0);
  await expect(page.locator('[data-current]')).toBeVisible();  // the gallery, at the image last seen
  // filters on a touch screen: a tap adds, a tap on a pill removes
  await page.getByRole('button', { name: /^Filters/ }).click();
  const sheet = page.getByRole('dialog');
  const models = sheet.getByLabel('Search model');
  await models.tap();
  const opts = sheet.getByRole('option');
  const [a, b] = [(await opts.nth(0).innerText()).split('\n')[0], (await opts.nth(1).innerText()).split('\n')[0]];
  await opts.nth(0).tap();
  await models.tap();
  await sheet.getByRole('option', { name: new RegExp(`^${b.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}`) }).tap();
  await expect(sheet.getByRole('button', { name: `Remove ${a}` })).toBeVisible();
  await expect(sheet.getByRole('button', { name: `Remove ${b}` })).toBeVisible();  // both: added, not replaced
  await sheet.getByText(a, { exact: true }).tap();  // the pill itself
  await expect(sheet.getByRole('button', { name: `Remove ${a}` })).toHaveCount(0);
  await sheet.getByText(b, { exact: true }).tap();
  await sheet.getByRole('button', { name: 'Close' }).click();
  // the compare table: each row's name on a line above it, no column of names
  await page.getByRole('button', { name: 'Arrange' }).tap();  // the tools changed seldom, folded away
  await page.locator('label', { hasText: /^Matrix$/ }).tap();
  await expect(page.getByRole('button', { name: 'Arrange (1)' })).toBeVisible();
  await expect(page.locator('table tr[class*="named"]').first()).toBeVisible();
  await expect(page.locator('table th[class*="_r_"], table th.r')).toHaveCount(0);
  await page.locator('label', { hasText: /^Grid$/ }).tap();
  await page.getByRole('button', { name: 'Arrange' }).tap();
  await expect(page.locator('label', { hasText: /^Grid$/ })).toHaveCount(0);
  // the card size: cards across
  const across = () => page.locator('section[data-scroll]:has([data-gallery])').evaluate(el => getComputedStyle(el).getPropertyValue('--across').trim());
  await expect.poll(across).toBe('2');
  await page.getByRole('button', { name: 'Smaller cards' }).tap();
  await expect.poll(across).toBe('3');
  await page.getByRole('button', { name: 'Larger cards' }).tap();
  await expect.poll(across).toBe('2');
});

test('a phone: the missing models of a workflow fit the screen, each name over its actions', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('tablist', { name: 'Tabs', exact: true }).getByRole('tab', { name: 'Canvas' }).click();
  await page.getByRole('button', { name: 'Open the canvas anyway' }).click();
  await page.getByRole('button', { name: 'Open', exact: true }).click();
  const chooser = page.waitForEvent('filechooser');
  await page.getByRole('menu').getByText('From file...').click();
  const long = 'Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16_a_very_long_name_for_a_file.safetensors';
  const loader = (id: number, v: string) => ({ id, type: 'CheckpointLoaderSimple', pos: [id * 320, 0], size: [300, 100], flags: {}, order: 0, mode: 0, inputs: [],
    outputs: [{ name: 'MODEL', type: 'MODEL', links: [] }, { name: 'CLIP', type: 'CLIP', links: [] }, { name: 'VAE', type: 'VAE', links: [] }],
    properties: { models: [{ name: v, url: `https://example.com/${v}`, directory: 'checkpoints' }] }, widgets_values: [v] });
  const wf = { last_node_id: 2, last_link_id: 0, links: [], groups: [], version: 0.4, nodes: [loader(1, long), loader(2, 'gone.safetensors')] };
  await (await chooser).setFiles({ name: 'models.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(wf)) });
  await expect(page.locator('.react-flow__minimap')).toHaveCount(0);  // no minimap on a phone: it covered the nodes
  await expect(page.getByRole('button', { name: /minimap/ })).toHaveCount(0);
  await page.getByRole('button', { name: 'Download...' }).or(page.getByRole('button', { name: 'Get...' })).first().click().catch(() => {});
  const win = page.getByRole('dialog').filter({ has: page.getByText('Missing models', { exact: true }) });
  await expect(win).toBeVisible();
  const width = page.viewportSize()!.width;
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);  // nothing scrolls sideways
  const row = win.getByRole('row').filter({ hasText: long });
  for (const l of [row.locator('code'), row.getByRole('button', { name: 'Download', exact: true }), row.getByRole('button', { name: 'Link...' })]) {
    const b = (await l.boundingBox())!;
    expect(b.x).toBeGreaterThanOrEqual(0);
    expect(b.x + b.width).toBeLessThanOrEqual(width);
  }
  const name = (await row.locator('code').boundingBox())!, get = (await row.getByRole('button', { name: 'Download', exact: true }).boundingBox())!;
  expect(get.y).toBeGreaterThanOrEqual(name.y + name.height - 1);  // the actions under the name, not beside it
});

test('Back undoes what was opened, in order: a window, the side panel, then the tab before', async ({ page }) => {
  await page.goto('/#tab=queue');
  await expect(page.getByRole('tab', { name: 'Queue' })).toHaveAttribute('aria-selected', 'true');  // the address names the tab
  await page.getByRole('tab', { name: 'Gallery' }).click();
  await expect(page).toHaveURL(/#tab=gallery/);
  const cards = page.locator('[data-gallery] [data-i]'), panel = page.getByRole('complementary', { name: 'Details' });
  await cards.first().click();  // a tap: its side panel
  await expect(panel).toBeVisible();
  await panel.getByRole('button', { name: 'New task...' }).click();
  const task = page.getByRole('dialog', { name: 'New task' });
  await expect(task).toBeVisible();
  await page.goBack();  // the window
  await expect(task).toHaveCount(0);
  await expect(panel).toBeVisible();
  await page.goBack();  // the side panel
  await expect(panel).toHaveCount(0);
  await expect(page.getByRole('tab', { name: 'Gallery' })).toHaveAttribute('aria-selected', 'true');
  await page.goBack();  // the tab before
  await expect(page.getByRole('tab', { name: 'Queue' })).toHaveAttribute('aria-selected', 'true');
  // closed with its own button: its step is gone too, so Back does not need pressing twice
  await page.getByRole('tab', { name: 'Gallery' }).click();
  await cards.first().click();
  await expect(panel).toBeVisible();
  await panel.getByRole('button', { name: 'Close' }).click();
  await expect(panel).toHaveCount(0);
  await page.goBack();
  await expect(page.getByRole('tab', { name: 'Queue' })).toHaveAttribute('aria-selected', 'true');
  // a tab left with its side panel open: Back returns to it as it was, and the next Back closes the panel
  await page.getByRole('tab', { name: 'Gallery' }).click();
  await cards.first().click();
  await expect(panel).toBeVisible();
  await page.getByRole('tab', { name: 'Queue' }).dispatchEvent('click');  // (the panel covers the tabs on a phone: as a desktop's click would)
  await expect(panel).toHaveCount(0);
  await page.goBack();
  await expect(page.getByRole('tab', { name: 'Gallery' })).toHaveAttribute('aria-selected', 'true');
  await expect(panel).toBeVisible();
  await page.goBack();
  await expect(panel).toHaveCount(0);
  await expect(page.getByRole('tab', { name: 'Gallery' })).toHaveAttribute('aria-selected', 'true');
});

test('a list of suggestions opening never widens the page (the screen jumped up and down without end)', async ({ page, request }) => {
  const items = (await (await request.get('/api/images?limit=3&meta=with')).json()).items as { id: number }[];
  await request.put('/api/attributes/collection/values', { data: { images: [items[0].id], value: 'pier/dusk' } });
  try {
    await page.goto('/#tab=gallery');
    await page.locator('[data-gallery] [data-i]').first().click();
    await page.getByRole('complementary', { name: 'Details' }).getByRole('button', { name: 'New task...' }).click();
    const task = page.getByRole('dialog', { name: 'New task' });
    await task.locator('textarea').first().fill('another prompt: the collection is then free to set');
    const field = task.getByRole('combobox', { name: 'Collection' });
    await expect(field).toBeEnabled();
    await page.setViewportSize({ width: 390, height: 360 });  // as with the keyboard up
    await field.tap();
    await field.fill('pier');
    await expect(page.getByRole('option', { name: 'pier/dusk' })).toBeVisible();
    for (let i = 0; i < 8; i++) { expect(await page.evaluate(() => window.innerWidth)).toBe(390); await page.waitForTimeout(80); }
  } finally {
    await request.put('/api/attributes/collection/values', { data: { images: [items[0].id], inherit: true } });
  }
});

test('a phone: the tools and their lists fit the screen; the side panel has its menu on a button', async ({ page }) => {
  const wide = () => page.evaluate(() => {  // what reaches past the screen's right edge, outside anything that scrolls sideways
    const out: string[] = [];
    for (const e of document.querySelectorAll<HTMLElement>('#root *')) {
      const r = e.getBoundingClientRect();
      if (!r.width || !e.checkVisibility() || r.right <= innerWidth + 1) continue;
      let p = e.parentElement, scrolls = false;
      while (p && !scrolls) { scrolls = /auto|scroll/.test(getComputedStyle(p).overflowX) && p.matches('nav, [role=tablist]'); p = p.parentElement; }
      if (!scrolls) out.push(e.tagName + ' ' + (e.textContent || '').slice(0, 20));
    }
    return out.slice(0, 3);
  });
  for (const tool of ['prompts', 'packs', 'downloads', 'models']) {
    await page.goto('/#tab=tools&tool=' + tool);  // (an address typed in: it opens)
    await expect(page.getByRole('navigation', { name: 'Sections' }).locator('[aria-current="page"]')).toHaveText(new RegExp(tool === 'packs' ? 'Node packs' : tool === 'downloads' ? 'Model downloads' : tool, 'i'));
    await page.waitForTimeout(600);
    if (tool === 'models') await page.getByRole('button', { name: /SDXL/ }).first().click();
    expect(await wide(), tool).toEqual([]);
  }
  expect((await page.getByPlaceholder(/Search/).first().boundingBox())!.width).toBeGreaterThan(100);  // the tools' search: wide enough to type in
  await page.goto('/#tab=gallery');
  await page.locator('[data-gallery] [data-i]').first().click();
  await page.getByRole('complementary', { name: 'Details' }).getByRole('button', { name: 'More actions' }).click();
  await expect(page.getByRole('menuitem', { name: /Move to trash/ })).toBeVisible();
});

test('the Matrix on a phone: the side panel swiped across walks the row, up and down the column, as the arrows', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('tablist', { name: 'Tabs', exact: true }).getByRole('tab', { name: 'Gallery' }).click();
  await page.getByRole('button', { name: 'Arrange' }).click();
  await page.getByText('Matrix', { exact: true }).click();
  const table = page.locator('[data-gallery] table');
  await expect(table.locator('[data-i]').first()).toBeVisible();
  // the row names on a line above each row, read across
  expect(await table.locator('tbody tr th').first().evaluate(el => getComputedStyle(el.querySelector('span span') ?? el).writingMode)).toBe('horizontal-tb');
  // where the arrows would go from the first card: a card is "current" (data-current) after a step
  const first = table.locator('[data-i]').first(), id = async () => (await page.locator('[data-gallery] [data-current]').getAttribute('data-i'));
  await first.tap();
  const panel = page.getByRole('complementary', { name: 'Details' });
  await expect(panel).toBeVisible();
  const cdp = await page.context().newCDPSession(page);
  const drag = async (x0: number, y0: number, x1: number, y1: number) => {
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: x0, y: y0 }] });
    for (let i = 1; i <= 5; i++) await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: x0 + (x1 - x0) * i / 5, y: y0 + (y1 - y0) * i / 5 }] });
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  };
  const start = await id();
  // the cards the arrows reach from the first: below it and beside it (nav.ts reads the table the same way)
  const below = await page.evaluate(i => { const all = [...document.querySelectorAll<HTMLElement>('[data-gallery] table [data-i]')];
    const pos = all.map(c => ({ i: c.dataset.i, r: (c.closest('tr') as HTMLTableRowElement).rowIndex, c: (c.closest('td') as HTMLTableCellElement).cellIndex }));
    pos.sort((a, b) => a.c - b.c || a.r - b.r); return pos[pos.findIndex(p => p.i === i) + 1]?.i; }, start);
  expect(below).toBeTruthy();
  await drag(195, 260, 200, 70);  // up: the one below
  await expect.poll(id).toBe(below);
  await drag(195, 70, 200, 260);  // down: back
  await expect.poll(id).toBe(start);
  await drag(300, 200, 80, 210);  // across, still: the next in the row
  await expect.poll(id).not.toBe(start);
});

test("the queue on a phone: the Order list shows every choice, seed and time too, with no scroll to find", async ({ page }) => {
  await page.goto('/#tab=queue');
  await page.getByLabel('Sort by').first().tap();
  for (const o of ['seed', 'time']) await expect(page.getByRole('option', { name: o })).toBeInViewport({ ratio: 1 });
  await page.getByRole('option', { name: 'seed' }).tap();
  await expect(page.getByLabel('Sort by').first()).toHaveValue('seed');
  await page.getByLabel('Sort by').first().tap();
  await page.getByRole('option', { name: 'queue' }).tap();
});

test('a phone: a field taken to type in is brought to a size one can read', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('tablist', { name: 'Tabs', exact: true }).getByRole('tab', { name: 'Canvas' }).click();
  await page.getByRole('button', { name: 'Open the canvas anyway' }).click();
  await page.getByRole('button', { name: 'Open', exact: true }).click();
  const chooser = page.waitForEvent('filechooser');
  await page.getByRole('menu').getByText('From file...').click();
  const text = (id: number) => ({ id, type: 'CLIPTextEncode', pos: [id * 520, id * 300], size: [400, 200], flags: {}, order: 0, mode: 0,
    inputs: [{ name: 'clip', type: 'CLIP', link: null }], outputs: [{ name: 'CONDITIONING', type: 'CONDITIONING', links: [] }], properties: {}, widgets_values: ['a cat'] });
  const wf = { last_node_id: 4, last_link_id: 0, links: [], groups: [], version: 0.4, nodes: [1, 2, 3, 4].map(text) };
  await (await chooser).setFiles({ name: 'far.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(wf)) });
  const field = page.locator('.react-flow__node textarea').nth(2);
  await expect(field).toBeVisible();
  const zoom = () => page.locator('.react-flow__viewport').evaluate(el => new DOMMatrix(getComputedStyle(el).transform).a);
  await expect.poll(zoom).toBeLessThan(0.5);  // four nodes fitted to a phone: far too small to read
  await field.focus();
  await expect.poll(zoom).toBeGreaterThanOrEqual(0.9);
  const b = (await field.boundingBox())!, v = page.viewportSize()!;
  expect(b.x).toBeGreaterThanOrEqual(0);
  expect(b.x + b.width).toBeLessThanOrEqual(v.width);       // the whole field across the screen
  expect(b.y).toBeLessThan(v.height / 2);                    // and in the upper part: the keyboard takes the lower
  let was = 0;
  await expect.poll(async () => { const z = await zoom(), same = z === was; was = z; return same; }).toBe(true);  // the move over (it takes a moment)
  await page.locator('.react-flow__node textarea').nth(2).fill('a dog');
  expect(await zoom()).toBe(was);                            // already readable: typing moves nothing
});

test('a finger held on a playing video changes its speed, and lets it go as it was', async ({ page }) => {
  const clip = await import('fs').then(fs => fs.readFileSync(new URL('./files/clip.webm', import.meta.url)));
  await page.route('**/clip.webm*', r => {
    const m = /bytes=(\d+)-(\d*)/.exec(r.request().headers()['range'] ?? ''), from = m ? +m[1] : 0, to = m?.[2] ? +m[2] : clip.length - 1;
    return r.fulfill({ status: m ? 206 : 200, body: clip.subarray(from, to + 1), contentType: 'video/webm',
      headers: { 'Accept-Ranges': 'bytes', ...(m ? { 'Content-Range': `bytes ${from}-${to}/${clip.length}` } : {}) } });
  });
  await page.route(/\/api\/images\?/, async r => {  // the first card is a video (this library has none)
    const res = await r.fetch().catch(() => null); if (!res) return;
    const body = await res.json();
    if (body.items?.[0]) body.items[0] = { ...body.items[0], path: 'videos/default/clip.webm', file: '/clip.webm', width: 640, height: 360 };
    await r.fulfill({ response: res, json: body });
  });
  await page.goto('/#tab=gallery');
  await page.locator('[data-i]').first().tap();
  const video = page.getByRole('complementary', { name: 'Details' }).locator('video');
  await expect.poll(() => video.evaluate((v: HTMLVideoElement) => !v.paused && v.currentTime > 0), { timeout: 15_000 }).toBe(true);
  const b = (await video.boundingBox())!, rate = () => video.evaluate((v: HTMLVideoElement) => v.playbackRate);
  const cdp = await page.context().newCDPSession(page);
  // the finger's press is taken over by the picture's dragging at once, which ended the hold before it began: no
  // finger ever changed the speed, though a mouse did
  for (const [x, speed] of [[0.8, 2], [0.2, 0.5]] as const) {
    const at = { x: b.x + b.width * x, y: b.y + b.height * 0.4 };
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [at] });
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: at.x + 1, y: at.y }] });  // (a finger is never quite still)
    await expect.poll(rate).toBe(speed);
    await expect(page.getByRole('status').filter({ hasText: `${speed}×` })).toBeVisible();
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
    await expect.poll(rate).toBe(1);
    expect(await video.evaluate((v: HTMLVideoElement) => v.paused)).toBe(false);
  }
});

test('a job waiting is put elsewhere in the queue with a finger held on its row; lifted without moving, the same finger is its menu', async ({ page, request }) => {
  await request.put('/api/queue/paused', { data: { paused: true } });
  const it = (await (await request.get('/api/images?limit=1&meta=with')).json()).items[0];
  const made = await (await request.post('/api/gen/submit', { data: { image_id: it.id, seed_mode: 'list', seed_spec: '52001-52004' } })).json();
  const order = async () => ((await (await request.get('/api/queue')).json()).pending as { id: string }[]).map(j => j.id);
  try {
    await page.goto('/#tab=queue');
    const rows = page.locator('tr[data-job]');
    await expect(rows).toHaveCount(4);
    const was = await order();
    const cdp = await page.context().newCDPSession(page);
    const touch = (type: 'touchStart' | 'touchMove' | 'touchEnd', p?: { x: number; y: number }) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: p ? [p] : [] });
    const mid = async (i: number, dy = 0) => { const b = (await rows.nth(i).boundingBox())!; return { x: b.x + b.width * 0.4, y: b.y + b.height / 2 + dy }; };
    // the last one, held, then taken above the first
    const from = await mid(3), to = await mid(0, -6);
    await touch('touchStart', from);
    await page.waitForTimeout(650);  // held: from now it is carried, not a scroll
    for (let k = 1; k <= 6; k++) await touch('touchMove', { x: from.x, y: from.y + (to.y - from.y) * k / 6 });
    await expect(rows.nth(0)).toHaveAttribute('data-drop', 'before');  // the line says where it would go
    await touch('touchEnd');
    await expect.poll(order).toEqual([was[3], was[0], was[1], was[2]]);
    await expect(page.getByRole('menu')).toHaveCount(0);  // carried: not its menu
    // held and lifted where it is: its menu, as before
    const here = await mid(1);
    await touch('touchStart', here);
    await page.waitForTimeout(650);
    await touch('touchEnd');
    await expect(page.getByRole('menu').first()).toBeVisible();
    expect(await order()).toEqual([was[3], was[0], was[1], was[2]]);
  } finally {
    await request.post('/api/queue/cancel', { data: { ids: made.ids ?? await order() } });
    await request.put('/api/queue/paused', { data: { paused: false } });
  }
});

test('what a window says beside Queue has a line of its own on a phone: the footer stays a footer', async ({ page }) => {
  const long = 'This video needs about 48 GB of memory at its decode and the machine has 31 GB free, so it waits for the other card to finish before it starts.';
  await page.route(/\/api\/(apply|enhance)\/plan/, r => r.fulfill({ json: { memory: { text: long, short: true }, pieces: null } }));
  await page.goto('/#tab=gallery');
  await page.getByRole('button', { name: 'New task' }).first().tap();
  const win = page.getByRole('dialog', { name: 'New task' });
  await win.getByText('Image or video', { exact: true }).tap();
  await win.getByRole('button', { name: 'Choose from the gallery...' }).tap();
  await page.getByRole('dialog', { name: 'Choose an image or a video' }).locator('button[aria-pressed]').first().tap();
  await win.getByRole('button', { name: 'Continue' }).tap();
  await win.getByRole('button', { name: 'Face...' }).tap();
  const foot = page.getByRole('dialog', { name: /^Enhance · Face/ }).locator('footer');
  await expect(foot.getByText(long)).toBeVisible();
  // the sentence has the footer's width to itself (beside the buttons it had what they left: with a third button, nothing)
  expect((await foot.getByText(long).boundingBox())!.width).toBeGreaterThan((await foot.boundingBox())!.width * 0.8);
  const box = (await foot.boundingBox())!;
  expect(box.height).toBeLessThan(200);  // (it was as tall as the sentence was long, a letter to a line)
  for (const name of ['Close', 'Queue']) {
    const whole = await foot.getByRole('button', { name, exact: true }).evaluate(el => el.scrollWidth <= el.clientWidth + 1);
    expect(whole, name).toBe(true);  // and its buttons are read whole
  }
});

test('a prompt in the side panel is text to take: a finger held on it brings no menu of ours, and a button copies all of it', async ({ page, context }) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  await page.goto('/');
  await page.locator('[data-i]').first().tap();
  const panel = page.getByRole('complementary', { name: 'Details' });
  const text = panel.locator('[data-press="own"]').first();  // the positive prompt
  await expect(text).not.toHaveText('');
  const positive = (await text.textContent())!;
  await text.scrollIntoViewIfNeeded();
  const b = (await text.boundingBox())!;
  await text.dispatchEvent('pointerdown', { pointerType: 'touch', isPrimary: true, clientX: b.x + 20, clientY: b.y + 8 });
  await page.waitForTimeout(700);  // held: the browser's own selection, not our menu
  await expect(page.getByRole('menu')).toHaveCount(0);
  await text.dispatchEvent('pointerup', { pointerType: 'touch', isPrimary: true, clientX: b.x + 20, clientY: b.y + 8 });
  // the menu event the phone sends of its own accord goes no further than the text (the browser shows its Copy)
  expect(await text.evaluate(el => { let got = false; const f = () => { got = true; }; document.body.addEventListener('contextmenu', f);
    el.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true })); document.body.removeEventListener('contextmenu', f); return got; })).toBe(false);
  expect(await text.evaluate(el => getComputedStyle(el.closest('[data-press="own"]')!).userSelect)).toBe('text');
  await page.waitForTimeout(400);
  await panel.getByRole('button', { name: 'Copy the positive prompt' }).tap();
  await expect.poll(() => page.evaluate(() => navigator.clipboard.readText())).toBe(positive);
});
