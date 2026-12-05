import { expect, test } from '@playwright/test';
test('dbg', async ({ page }) => {
  await page.goto('/'); await expect(page.getByRole('tab', { name: /Gallery/ })).toBeVisible();
  const side = page.getByRole('complementary').first();
  const model = side.getByLabel('Search model');
  await model.fill('cyber');
  await expect(side.getByRole('option', { name: /cyberrealisticXL_v60/ })).toBeVisible();
  await page.keyboard.press('ArrowDown');
  await page.waitForTimeout(100);
  console.log('selected', await side.locator('[data-combobox-selected]').count());
});
