// The gallery's keys not covered elsewhere: PageUp and PageDown through the layers of the stacks, Delete on the
// current card, Esc clearing the selection, and Space opening New task for every image selected.
import { expect, test, type Page } from './fixtures';

test.beforeEach(async ({ page }) => {
  page.on('dialog', d => { throw new Error(`native ${d.type()} dialog: ${d.message()}`); });
  page.on('pageerror', e => { throw e; });
  await page.goto('/');
  await expect(page.getByText('28 images', { exact: true })).toBeVisible();
});

const cards = (page: Page) => page.locator('[data-gallery] [data-i]');
const pick = async (page: Page, i: number) => { await cards(page).nth(i).hover(); await cards(page).nth(i).locator('[data-select]').click(); };

test('PageUp and PageDown step through the layers of the stacks, past the ends to all of them', async ({ page }) => {
  await page.getByRole('button', { name: 'Stack by' }).click();
  await page.getByRole('menuitemcheckbox', { name: 'CFG' }).click();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('menuitemcheckbox', { name: 'CFG' })).toBeHidden();
  const stacks = page.locator('button[title*=" variations: "]');
  await expect(stacks.first()).toBeVisible();
  await page.mouse.move(2, 2);
  await page.keyboard.press('PageUp');
  await expect(page.getByText(/^1\/3$/)).toBeVisible();
  await expect(stacks).toHaveCount(0);  // one card per stack
  await page.keyboard.press('PageUp');
  await expect(page.getByText(/^2\/3$/)).toBeVisible();
  await page.keyboard.press('PageDown');
  await expect(page.getByText(/^1\/3$/)).toBeVisible();
  await page.keyboard.press('PageDown');  // past the first: every stack whole again
  await expect(stacks.first()).toBeVisible();
  await page.keyboard.press('PageDown');  // and from there, the last layer
  await expect(page.getByText(/^3\/3$/)).toBeVisible();
});

test('Delete on the current card asks before moving it to the trash; Esc on the question keeps it', async ({ page }) => {
  await cards(page).nth(2).click({ position: { x: 24, y: 24 } });
  await page.keyboard.press('Escape');  // the panel closed: the card is still the current one
  await expect(cards(page).nth(2)).toHaveAttribute('data-current', 'true');
  await page.keyboard.press('Delete');
  const ask = page.getByRole('dialog', { name: 'Move 1 image to the trash?' });
  await expect(ask).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(ask).toHaveCount(0);
  await expect(page.getByText('28 images', { exact: true })).toBeVisible();
  await page.keyboard.press('Delete');
  await ask.getByRole('button', { name: 'Move to trash' }).click();
  await expect(page.getByText('27 images', { exact: true })).toBeVisible();
});

test('Esc clears the selection; Space opens New task for every image selected', async ({ page }) => {
  await pick(page, 0); await pick(page, 1); await pick(page, 2);
  const bar = page.getByRole('toolbar', { name: 'Selection' });
  await expect(bar.getByText('3 selected')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(bar).toHaveCount(0);
  await pick(page, 3); await pick(page, 4);
  await page.mouse.move(2, 2);
  await page.keyboard.press(' ');
  const task = page.getByRole('dialog', { name: /New task/ });
  await expect(task.getByText('2 images')).toBeVisible();
});
