// The full screen picture and the menus on a phone: one picture on a plain background, filling the screen; its
// buttons back with a tap; menus that open their submenus in place and scroll; deleting for good without a keyboard.
import { devices } from '@playwright/test';
import { expect, test, type Page } from './fixtures';

test.use({ ...devices['iPhone 13'], defaultBrowserType: 'chromium', permissions: ['clipboard-read', 'clipboard-write'] });
test.beforeEach(async ({ page }) => {
  await page.addLocatorHandler(page.getByLabel('Live preview'), () => page.getByRole('button', { name: 'Minimise preview' }).click());
  await page.goto('/#tab=gallery');
  await page.locator('[data-i]').first().tap();
});
const panel = (page: Page) => page.getByRole('complementary', { name: 'Details' });

test('full screen: the picture alone on black, as large as fits; a tap hides its buttons and brings them back', async ({ page }) => {
  await panel(page).getByRole('button', { name: 'Full screen' }).tap();
  const view = panel(page).locator('[data-viewer]'), pic = view.locator('img[data-main]');
  await expect.poll(() => pic.evaluate((i: HTMLImageElement) => i.complete && i.naturalWidth > 0)).toBe(true);
  await expect(view).not.toHaveAttribute('data-holder');
  expect(await view.evaluate(e => getComputedStyle(e).backgroundImage)).toBe('none');  // nothing behind it once it is here
  const screen = page.viewportSize()!, natural = await pic.evaluate((i: HTMLImageElement) => i.naturalWidth / i.naturalHeight), box = (await pic.boundingBox())!;
  const most = Math.min(screen.width, screen.height * natural), whole = await pic.evaluate((i: HTMLImageElement) => i.naturalWidth);
  expect(box.width).toBeGreaterThan(Math.min(most, whole) - 3);  // the screen's size (or its own, for a small one), not half a screen's
  const exit = panel(page).getByRole('button', { name: 'Exit full screen' }).first();
  await expect(exit).toBeVisible();
  await pic.tap();
  await expect(exit).toBeHidden();
  await page.waitForTimeout(600);  // another tap, not a double one
  await pic.tap();
  await expect(exit).toBeVisible();
});

test('while a picture loads, its small one stands in for it once, not as tiles', async ({ page }) => {
  await page.route(/^https?:\/\/[^/]+\/(file|preview)\/\d/, () => {});  // the large ones never come (the pictures' own addresses: not the page's files in a folder of that name)
  await page.reload();
  await page.locator('[data-i]').first().tap();
  await panel(page).getByRole('button', { name: 'Full screen' }).tap();
  const view = panel(page).locator('[data-viewer][data-holder]');
  await expect(view).toHaveCSS('background-repeat', 'no-repeat');
  await expect(view).toHaveCSS('background-size', 'contain');
});

test('the image menu fits and scrolls; a submenu opens in place, with the way back; both ways to delete are there', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 480 });
  await panel(page).getByRole('button', { name: 'More actions' }).tap();
  const menu = page.getByRole('menu');
  const fits = async () => { const b = (await menu.boundingBox())!; expect(b.y).toBeGreaterThanOrEqual(0); expect(b.y + b.height).toBeLessThanOrEqual(480); };
  await expect(menu).toHaveCount(1);
  await fits();
  expect(await menu.evaluate(e => e.scrollHeight > e.clientHeight)).toBe(true);  // more than fits: it scrolls
  await menu.getByRole('menuitem', { name: 'Show only' }).tap();
  await expect(menu).toHaveCount(1);  // in place, not beside it
  await expect(menu.getByRole('menuitem', { name: 'Clear all filters' })).toBeVisible();
  await fits();
  await menu.getByRole('menuitem', { name: 'Back from Show only' }).tap();
  await expect(menu.getByRole('menuitem', { name: 'Move to trash...' })).toBeAttached();
  await menu.getByRole('menuitem', { name: 'Delete...' }).tap();
  await expect(page.getByRole('dialog').getByRole('button', { name: 'Delete' })).toBeVisible();
  await page.getByRole('dialog').getByRole('button', { name: 'Cancel' }).tap();
});

test('Copy image puts the picture itself on the clipboard', async ({ page }) => {
  await panel(page).getByRole('button', { name: 'More actions' }).tap();
  await page.getByRole('menuitem', { name: 'Copy image' }).tap();
  await expect(page.getByText('Image copied')).toBeVisible();
  expect(await page.evaluate(async () => (await navigator.clipboard.read())[0].types)).toContain('image/png');
});
