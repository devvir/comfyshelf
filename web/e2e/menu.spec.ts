// The top bar's tabs and the menu behind the avatar (features/shell/Avatar.tsx, app/menu.ts).
import { expect, menu, test } from './fixtures';

test('the bar has Start, Gallery, Queue, Canvas and Explore; the menu has the rest, in its parts', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('banner').getByRole('tab')).toHaveText(['Start', 'Gallery', 'Queue', 'Canvas', 'Explore']);
  await page.getByRole('banner').getByRole('button', { name: 'Menu' }).click();
  const m = page.getByRole('menu');
  await expect(m.getByRole('menuitem')).toHaveText(['Tools', 'Library', 'Settings', 'Shortcuts', 'Scan file system', 'Restart engine', 'Update', 'Documentation']);
  await expect(m.locator('.mantine-Menu-divider')).toHaveCount(2);  // three parts: no Log out without a password
  await page.keyboard.press('Escape');
});

test('Tools and Library are pages of their own; an old link to a library tool opens Library', async ({ page }) => {
  await page.goto('/');
  await menu(page, 'Tools');
  const sections = page.getByRole('navigation', { name: 'Sections' });
  await expect(sections.getByText('Enhance', { exact: true })).toBeVisible();
  await expect(sections.getByText('ComfyUI', { exact: true })).toBeVisible();
  await expect(sections.getByText('Models', { exact: true })).toHaveCount(0);
  await menu(page, 'Library');
  await expect(sections.getByText('Models', { exact: true })).toBeVisible();
  await expect(sections.getByText('Node packs', { exact: true })).toBeVisible();
  await expect(sections.getByText('Import', { exact: true })).toBeVisible();
  await expect(sections.getByText('Enhance', { exact: true })).toHaveCount(0);
  await page.goBack();  // Back: the page before
  await expect(sections.getByText('Enhance', { exact: true })).toBeVisible();
  await page.goto('/#tab=tools&tool=prompts');
  await page.reload();
  await expect(page).toHaveURL(/#tab=library&tool=prompts/);
});

test('Documentation, Settings and Scan file system from the menu', async ({ page }) => {
  await page.goto('/');
  await menu(page, 'Documentation');
  await expect(page).toHaveURL(/#tab=help/);
  await menu(page, 'Settings');
  await expect(page.getByRole('dialog', { name: 'Settings' })).toBeVisible();
  await page.keyboard.press('Escape');
  await menu(page, 'Scan file system');
  await page.getByRole('contentinfo', { name: 'Status' }).getByRole('button', { name: 'Library log' }).click();
  await expect(page.getByRole('region', { name: 'Logs' }).getByText(/scan/).first()).toBeVisible();
});
