// A phone has no right click: the selection bar holds what the image menu does. Picked in Select mode, images are
// given attributes, moved to the trash, restored from it and deleted for good from the bar.
import { devices } from '@playwright/test';
import { expect, test, type APIRequestContext, type Page } from './fixtures';

test.use({ ...devices['iPhone 13'], defaultBrowserType: 'chromium' });

test.beforeEach(async ({ page }) => {
  page.on('pageerror', e => { throw e; });
  await page.addLocatorHandler(page.getByLabel('Live preview'), () => page.getByRole('button', { name: 'Minimise preview' }).click());
  await page.goto('/#tab=gallery');
  await expect(page.locator('[data-i]').first()).toBeVisible();
});

const bar = (page: Page) => page.getByRole('toolbar', { name: 'Selection' });
async function pickTwo(page: Page) {
  await page.getByRole('button', { name: 'Select', exact: true }).click();
  await page.locator('[data-i]').nth(0).tap();
  await page.locator('[data-i]').nth(1).tap();
  await expect(bar(page)).toContainText('2 selected');
}
const trashed = async (request: APIRequestContext) => (await (await request.get('/api/images', { params: { meta: 'trash' } })).json()).total as number;

test("the phone's selection bar: Attributes... opens the window for the images picked", async ({ page }) => {
  await pickTwo(page);
  await bar(page).getByRole('button', { name: 'Attributes...' }).click();
  const win = page.getByRole('dialog', { name: 'Attributes' });
  await expect(win).toBeVisible();
  await expect(win.getByText('2 images')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(win).toHaveCount(0);
});

test("the phone's selection bar: Move to trash asks, then the images are in the trash, where Restore brings them back", async ({ page, request }) => {
  await pickTwo(page);
  await bar(page).getByRole('button', { name: 'Move to trash...' }).click();
  await page.getByRole('dialog', { name: 'Move 2 images to the trash?' }).getByRole('button', { name: 'Move to trash' }).click();
  await expect(page.getByText('2 images moved to the trash.')).toBeVisible({ timeout: 15_000 });  // a toast: shown once the server answers
  await expect.poll(() => trashed(request)).toBe(2);
  // the trash alone, from the filters sheet
  await page.getByRole('button', { name: /^Filters/ }).click();
  const sheet = page.getByRole('dialog');
  await sheet.getByRole('button', { name: /^Trashed/ }).click();
  await sheet.getByRole('button', { name: /^Kept/ }).click();
  await sheet.getByRole('button', { name: 'Close' }).click();
  await expect(page.locator('[data-i]')).toHaveCount(2);
  await page.locator('[data-i]').nth(0).tap();  // still in Select mode: a tap picks
  await page.locator('[data-i]').nth(1).tap();
  await expect(bar(page).getByRole('button', { name: 'Move to trash...' })).toHaveCount(0);
  await expect(bar(page).getByRole('button', { name: 'Delete...' })).toBeVisible();
  await bar(page).getByRole('button', { name: 'Restore' }).click();
  await expect(page.getByText('2 images restored.')).toBeVisible({ timeout: 15_000 });  // a toast: shown once the server answers
  await expect.poll(() => trashed(request)).toBe(0);
});
