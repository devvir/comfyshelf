// A phone: the tabs along the bottom, the filters as a sheet, Select mode and a long press in place of
// Ctrl+click and right-click, the side panel and windows filling the screen, the canvas held back.
import { devices, expect, test } from '@playwright/test';

test.use({ ...devices['iPhone 13'], defaultBrowserType: 'chromium' });

test('the gallery on a phone: tab bar, filters sheet, Select mode, a long press, the side panel', async ({ page }) => {
  await page.goto('/');
  const bar = page.getByRole('tablist', { name: 'Tabs' });
  await expect(bar).toBeVisible();
  await bar.getByRole('tab', { name: 'Gallery' }).click();
  await expect(page.getByRole('button', { name: /^Filters/ })).toBeVisible();
  await page.getByRole('button', { name: /^Filters/ }).click();  // the sheet
  const sheet = page.getByRole('dialog');
  await expect(sheet.getByPlaceholder('Search prompt, path or #hash')).toBeVisible();
  await sheet.getByPlaceholder('Search prompt, path or #hash').fill('photo');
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
  const panel = page.getByRole('complementary', { name: 'Image details' });
  await expect(panel).toBeVisible();
  expect((await panel.boundingBox())!.width).toBe(390);
  await panel.getByRole('button', { name: 'Close' }).click();
  await expect(panel).toHaveCount(0);
  await bar.getByRole('tab', { name: 'Canvas' }).click();  // held back
  await expect(page.getByText('The canvas needs a large screen')).toBeVisible();
  await page.getByRole('button', { name: 'Open the canvas anyway' }).click();
  await expect(page.getByText('Empty workflow')).toBeVisible();
  await page.getByRole('button', { name: 'Settings' }).click();  // windows fill the screen
  const win = page.getByRole('dialog');
  await expect(win).toBeVisible();
  expect((await win.boundingBox())!.width).toBe(390);
});
