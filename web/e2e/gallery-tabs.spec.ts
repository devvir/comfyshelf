// The gallery's tabs: each tab's menu (Rename, Name by what it shows, New tab, Close, Close the other tabs), the
// middle click, and the name a tab takes from what it shows. app.spec.ts has the tabs' own views and Back.
import { devices } from '@playwright/test';
import { expect, test, type Page } from './fixtures';

test.beforeEach(async ({ page }) => {
  page.on('dialog', d => { throw new Error(`native ${d.type()} dialog: ${d.message()}`); });
  page.on('pageerror', e => { throw e; });
  await page.goto('/');
  await expect(page.getByText('28 images', { exact: true })).toBeVisible();
});

const strip = (page: Page) => page.getByRole('tablist', { name: 'Gallery tabs' });
const tabs = (page: Page) => strip(page).getByRole('tab');
const menu = (page: Page) => page.getByRole('menu').first();
const search = (page: Page) => page.getByPlaceholder('Search name, prompt, path or #hash');

test("a tab's menu: Rename keeps the name given whatever it shows, until Name by what it shows", async ({ page }) => {
  await expect(tabs(page).first()).toHaveText(/All images/);
  await tabs(page).first().click({ button: 'right' });
  await expect(menu(page).getByRole('menuitem', { name: 'Close', exact: true })).toHaveCount(0);  // the only tab: not closed
  await expect(menu(page).getByRole('menuitem', { name: 'Name by what it shows' })).toHaveCount(0);  // no name given yet
  await menu(page).getByRole('menuitem', { name: 'Rename...' }).click();
  const ask = page.getByRole('dialog', { name: 'Rename tab' });
  await expect(ask.getByLabel('Name')).toHaveValue('All images');
  await ask.getByLabel('Name').fill('Cafe shots');
  await ask.getByRole('button', { name: 'Rename' }).click();
  await expect(tabs(page).first()).toHaveText(/Cafe shots/);
  await search(page).fill('cafe');
  await expect(page.getByText('28 images', { exact: true })).toHaveCount(0);  // the search is in use
  await expect(tabs(page).first()).toHaveText(/Cafe shots/);  // the name given stays
  await page.reload();
  await expect(tabs(page).first()).toHaveText(/Cafe shots/);
  await tabs(page).first().click({ button: 'right' });
  await menu(page).getByRole('menuitem', { name: 'Name by what it shows' }).click();
  await expect(tabs(page).first()).toHaveText(/cafe/);
  // Esc on the question: the name stays
  await tabs(page).first().click({ button: 'right' });
  await menu(page).getByRole('menuitem', { name: 'Rename...' }).click();
  await ask.getByLabel('Name').fill('Not taken');
  await page.keyboard.press('Escape');
  await expect(ask).toBeHidden();
  await expect(tabs(page).first()).toHaveText(/cafe/);
});

test("a tab's menu: New tab, Close, and Close the other tabs; a middle click closes a tab", async ({ page }) => {
  await tabs(page).first().click({ button: 'right' });
  await menu(page).getByRole('menuitem', { name: 'New tab' }).click();
  await expect(tabs(page)).toHaveCount(2);
  await expect(tabs(page).nth(1)).toHaveAttribute('aria-selected', 'true');
  await strip(page).getByRole('button', { name: 'New tab (Alt+N)' }).click();
  await strip(page).getByRole('button', { name: 'New tab (Alt+N)' }).click();
  await expect(tabs(page)).toHaveCount(4);
  await tabs(page).nth(3).click({ button: 'middle' });
  await expect(tabs(page)).toHaveCount(3);
  await tabs(page).nth(1).click();
  await search(page).fill('walking');
  await tabs(page).nth(1).click({ button: 'right' });
  await menu(page).getByRole('menuitem', { name: 'Close the other tabs' }).click();
  await expect(tabs(page)).toHaveCount(1);
  await expect(tabs(page).first()).toHaveText(/walking/);  // the one kept is the one whose menu it was
  await expect(search(page)).toHaveValue('walking');
  await strip(page).getByRole('button', { name: 'New tab (Alt+N)' }).click();
  await tabs(page).first().click({ button: 'right' });
  await menu(page).getByRole('menuitem', { name: 'Close', exact: true }).click();
  await expect(tabs(page)).toHaveCount(1);
  await expect(strip(page).getByRole('button', { name: /^Close/ })).toHaveCount(0);
});

test('a tab is named by its first filter when it has no search', async ({ page }) => {
  const side = page.getByRole('complementary').first();
  await side.getByLabel('Search model').click();
  await side.getByRole('option', { name: /cyberrealisticXL_v60/ }).click();
  await expect(tabs(page).first()).toHaveText(/cyberrealisticXL_v60/);
  await side.getByRole('button', { name: /Remove cyberrealisticXL_v60/ }).click();
  await expect(tabs(page).first()).toHaveText(/All images/);
});

const named = async (page: Page, names: string[]) => {  // that many tabs, named so, the last one open
  for (let i = 0; i < names.length; i++) {
    if (i) await strip(page).getByRole('button', { name: 'New tab (Alt+N)' }).click();
    await expect(tabs(page)).toHaveCount(i + 1);
    await tabs(page).nth(i).dblclick();
    const ask = page.getByRole('dialog', { name: 'Rename tab' });
    await ask.getByLabel('Name').fill(names[i]);
    await ask.getByRole('button', { name: 'Rename' }).click();
    await expect(ask).toBeHidden();
    await expect(page.locator('.mantine-Modal-overlay')).toHaveCount(0);  // (it fades out over the tabs)
    await expect(tabs(page).nth(i)).toHaveText(new RegExp(names[i]));
  }
};
const order = (page: Page) => tabs(page).locator('span[title]').allTextContents();
const middle = async (page: Page, i: number) => { const b = (await tabs(page).nth(i).boundingBox())!; return { x: b.x + 25, y: b.y + b.height / 2, right: b.x + b.width - 6 }; };

test('a double click on a tab renames it, and a tab dragged goes to another place and stays there', async ({ page }) => {
  await named(page, ['One', 'Two', 'Three']);
  const from = await middle(page, 0), to = await middle(page, 2);
  await page.mouse.move(from.x, from.y);
  await page.mouse.down();
  await page.mouse.move(from.x + 12, from.y);
  await page.mouse.move(to.right, to.y, { steps: 5 });
  await expect(tabs(page).nth(2)).toHaveAttribute('data-drop', 'after');
  await page.mouse.up();
  await expect.poll(() => order(page)).toEqual(['Two', 'Three', 'One']);
  await expect(tabs(page).nth(1)).toHaveAttribute('aria-selected', 'true');  // the drag is not a click: the tab that was open still is
  await page.reload();
  await expect.poll(() => order(page)).toEqual(['Two', 'Three', 'One']);
  await tabs(page).nth(2).click({ button: 'right' });
  await expect(menu(page).getByRole('menuitem', { name: 'Move right' })).toBeDisabled();
  await menu(page).getByRole('menuitem', { name: 'Move left' }).click();
  await expect.poll(() => order(page)).toEqual(['Two', 'One', 'Three']);
  await tabs(page).nth(0).click();  // a click still opens one
  await expect(tabs(page).nth(0)).toHaveAttribute('aria-selected', 'true');
});

test.describe('with a finger', () => {
  const { defaultBrowserType: _, ...phone } = devices['Pixel 7'];
  test.use(phone);

  test('a tab held is its menu, a tab held and moved goes elsewhere, and a quick swipe scrolls the tabs', async ({ page }) => {
    await named(page, ['One', 'Two', 'Three']);
    const cdp = await page.context().newCDPSession(page);
    const touch = (type: 'touchStart' | 'touchMove' | 'touchEnd', x = 0, y = 0) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: type === 'touchEnd' ? [] : [{ x, y }] });
    const from = await middle(page, 0), to = await middle(page, 1);
    await touch('touchStart', from.x, from.y);
    await expect(tabs(page).first()).toHaveAttribute('data-sorting', 'true');  // held: it can be moved now
    await touch('touchMove', from.x + 15, from.y); await touch('touchMove', to.x, to.y); await touch('touchMove', to.right, to.y);
    await expect(tabs(page).nth(1)).toHaveAttribute('data-drop', 'after');
    await touch('touchEnd');
    await expect.poll(() => order(page)).toEqual(['Two', 'One', 'Three']);
    await expect(page.getByRole('menu')).toHaveCount(0);
    await touch('touchStart', from.x, from.y);
    await expect(tabs(page).first()).toHaveAttribute('data-sorting', 'true');
    await touch('touchEnd');
    await page.waitForTimeout(400);
    await expect(menu(page).getByRole('menuitem', { name: 'Rename...' })).toBeVisible();
    await page.keyboard.press('Escape');
    await expect(page.getByRole('menu')).toHaveCount(0);
    await touch('touchStart', to.x, to.y);
    for (const by of [15, 30, 45]) await touch('touchMove', to.x - by, to.y);
    await page.waitForTimeout(600);
    await touch('touchEnd');
    expect(await order(page)).toEqual(['Two', 'One', 'Three']);
    await expect(page.getByRole('menu')).toHaveCount(0);
  });

  test("an artifact held is its menu, which opens the artifact's file in a new tab", async ({ page }) => {
    await page.route(/\/api\/images\/\d+$/, async r => {
      const res = await r.fetch();
      await r.fulfill({ response: res, json: { ...await res.json(), artifacts: 1 } });
    });
    await page.route(/\/api\/images\/\d+\/artifacts$/, async r => {
      const thumb = await page.locator('[data-i] img').first().getAttribute('src');
      await r.fulfill({ json: [{ id: 55, kind: 'stage', label: 'Before the upscale', file: thumb, thumb, width: 100, height: 100, video: false }] });
    });
    await page.locator('[data-i]').first().tap();
    const art = page.locator('[data-artifact="55"]');
    await art.scrollIntoViewIfNeeded();
    await expect(art.locator('img')).toBeVisible();
    const b = (await art.locator('img').boundingBox())!, cdp = await page.context().newCDPSession(page);
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: b.x + 40, y: b.y + 40 }] });
    await page.waitForTimeout(900);  // (longer than the phone's own long press, which comes at about the same time)
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
    await page.waitForTimeout(400);  // the finger lifted is not a press beside the menu: it stays
    await expect(menu(page).getByRole('menuitem', { name: 'Compare with the image' })).toBeVisible();
    await expect(menu(page).getByRole('menuitem', { name: 'Add to gallery' })).toBeVisible();
    const [opened] = await Promise.all([page.context().waitForEvent('page'), menu(page).getByRole('menuitem', { name: 'Open in a new tab' }).tap()]);
    expect(opened.url()).toContain('/thumb/');
  });
});
