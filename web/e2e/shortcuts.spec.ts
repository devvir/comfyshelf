// The Shortcuts window, and what keys do: an action of a menu given keys, the same keys in two areas, keys moved from
// one action to another, kept for the user.
import { expect, test, type Page } from '@playwright/test';

const cards = (page: Page) => page.locator('[data-i]');
const win = (page: Page) => page.getByRole('dialog', { name: 'Shortcuts' });
const open = async (page: Page, area?: string) => {
  await page.getByRole('button', { name: 'Menu', exact: true }).click();
  await page.getByRole('menuitem', { name: /^Shortcuts/ }).click();
  if (area) await win(page).getByRole('tab', { name: area, exact: true }).or(win(page).getByRole('button', { name: area, exact: true })).first().click();
};
const give = async (page: Page, label: string, keys: string) => { await win(page).getByRole('button', { name: `Add keys to ${label}`, exact: true }).click(); await page.keyboard.press(keys); };

test.beforeEach(async ({ page, request }) => { await request.put('/api/prefs', { data: { key: 'shortcuts.window.keys', value: null } }); await page.goto('/#tab=gallery'); await expect(cards(page).first()).toBeVisible(); });
test.afterEach(async ({ request }) => { await request.put('/api/prefs', { data: { key: 'shortcuts.window.keys', value: null } }); });

test('an action with no keys is given some: they run it, show in its menu, and are there after a reload', async ({ page }) => {
  await open(page, 'Gallery');
  await give(page, 'Face', 'Shift+E');
  await expect(win(page).getByRole('button', { name: 'Remove Shift+E from Face' })).toBeVisible();
  await page.keyboard.press('Escape');
  await page.reload();
  await expect(cards(page).first()).toBeVisible();
  await page.keyboard.press('ArrowRight');
  await page.keyboard.press('Shift+E');
  await expect(page.getByRole('dialog', { name: /Enhance|Face/ }).first()).toBeVisible();
  await page.keyboard.press('Escape');
  await cards(page).first().click({ button: 'right' });
  await page.getByRole('menuitem', { name: 'Enhance' }).hover();
  await expect(page.getByRole('menuitem', { name: /Face/ })).toHaveAttribute('aria-keyshortcuts', 'Shift+E');
});

test('a list opens over the image by its key, and is chosen from with the arrows', async ({ page }) => {
  await page.keyboard.press('ArrowRight');
  await page.keyboard.press('v');
  const menu = page.getByRole('menu');
  await expect(menu.getByRole('menuitem', { name: 'Wan...' })).toBeVisible();
  await page.keyboard.press('ArrowDown');
  await page.keyboard.press('Enter');
  await expect(page.getByRole('dialog', { name: 'New task' })).toBeVisible();
});

test('keys another action has are moved after asking, and the button puts them back', async ({ page }) => {
  await open(page, 'Gallery');
  await give(page, 'Refresh', 'g');
  const ask = page.getByRole('dialog', { name: 'Use G for “Refresh”?' });
  await expect(ask).toContainText('Grid or Matrix');
  await ask.getByRole('button', { name: 'Use here' }).click();
  await expect(win(page).getByRole('button', { name: 'Remove G from Refresh' })).toBeVisible();
  await expect(win(page).getByRole('button', { name: 'Remove G from Grid or Matrix' })).toHaveCount(0);
  await win(page).getByRole('button', { name: 'Reset all' }).click();
  await page.getByRole('dialog', { name: 'Reset all shortcuts?' }).getByRole('button', { name: 'Reset', exact: true }).click();
  await expect(win(page).getByRole('button', { name: 'Remove G from Grid or Matrix' })).toBeVisible();
  await expect(win(page).getByRole('button', { name: 'Remove G from Refresh' })).toHaveCount(0);
});

test('the same key does each area its own: N is a new task, and a node on the canvas; Esc and typing are left alone', async ({ page }) => {
  await page.keyboard.press('n');
  await expect(page.getByRole('dialog', { name: 'New task' })).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('dialog', { name: 'New task' })).toHaveCount(0);
  await page.keyboard.press('Control+f');
  await page.keyboard.type('n');
  await expect(page.getByRole('dialog', { name: 'New task' })).toHaveCount(0);
  await page.keyboard.press('Escape');
  await page.goto('/#tab=canvas');
  await expect(page.getByRole('button', { name: 'Add node' }).first()).toBeVisible();
  await page.locator('.react-flow__pane').click({ position: { x: 30, y: 30 } });
  await page.keyboard.press('n');
  await expect(page.getByPlaceholder(/Search/).last()).toBeFocused();
  await expect(page.getByRole('dialog', { name: 'New task' })).toHaveCount(0);
});

test('recording keys can be called off, and says why keys cannot be used', async ({ page }) => {
  await open(page, 'Gallery');
  const add = win(page).getByRole('button', { name: 'Add keys to Face', exact: true }), removes = win(page).getByRole('button', { name: /^Remove .* from Face$/ });
  await add.click();
  await expect(add).toHaveText('Press keys…');
  await page.keyboard.down('Control');
  await expect(add).toHaveText('Ctrl+…');  // what is held so far
  await page.keyboard.up('Control');
  await page.keyboard.press('Escape');  // called off: nothing recorded, and the window stays
  await expect(add).toHaveText('+');
  await expect(win(page)).toBeVisible();
  await add.click();
  await win(page).getByLabel('Search shortcuts').click();
  await expect(add).toHaveText('+');
  await expect(removes).toHaveCount(0);
  await win(page).getByLabel('Search shortcuts').fill('ctrl+b');  // by its keys, in every area
  await expect(win(page).getByRole('button', { name: 'Remove Ctrl+B from Bypass' })).toBeVisible();
  await win(page).getByLabel('Search shortcuts').fill('');
  // kept by the browser: said, and not recorded
  await add.click();
  await page.keyboard.press('Control+t');
  await expect(page.getByText(/The browser keeps Ctrl\+T for itself/)).toBeVisible();
  await expect(removes).toHaveCount(0);
  // never arrived (another tab or window came up)
  await add.click();
  await page.evaluate(() => window.dispatchEvent(new Event('blur')));
  await expect(page.getByText(/The keys did not reach ComfyShelf/)).toBeVisible();
  await expect(add).toHaveText('+');
  // the browser has a use for them: asked first
  await add.click();
  await page.keyboard.press('Control+l');
  const ask = page.getByRole('dialog', { name: 'Use Ctrl+L for “Face”?' });
  await expect(ask).toContainText('goes to the address bar');
  await page.keyboard.press('Escape');
  await expect(ask).toHaveCount(0);
  await expect(removes).toHaveCount(0);
  // a Space recorded does not press the button it was recorded on; the one that had it is asked about, and can be left alone
  await add.click();
  await page.keyboard.press('Space');
  await expect(page.getByRole('dialog', { name: 'Use Space for “Face”?' })).toContainText('“New task”');
  await page.keyboard.press('Escape');
  await expect(removes).toHaveCount(0);
  await expect(add).toHaveText('+');
});

test('putting an action back asks for keys that another one has by now', async ({ page }) => {
  await open(page, 'Gallery');
  await give(page, 'Refresh', 'g');
  await page.getByRole('dialog', { name: 'Use G for “Refresh”?' }).getByRole('button', { name: 'Use here' }).click();
  await win(page).getByRole('button', { name: 'Reset Grid or Matrix' }).click();
  await page.getByRole('dialog', { name: 'Use G for “Grid or Matrix”?' }).getByRole('button', { name: 'Use here' }).click();
  await expect(win(page).getByRole('button', { name: 'Remove G from Grid or Matrix' })).toBeVisible();
  await expect(win(page).getByRole('button', { name: 'Remove G from Refresh' })).toHaveCount(0);
  await expect(win(page).getByRole('button', { name: 'Remove R from Refresh' })).toBeVisible();
});
