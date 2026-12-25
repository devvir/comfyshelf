// The image's place in the whole list, in the side panel (12/28): it follows the arrows, page after page, and takes
// you to a number.
import { expect, test, type Page } from './fixtures';

const panel = (page: Page) => page.getByRole('complementary', { name: 'Details' });
const place = (page: Page) => panel(page).locator('[data-place]');
async function goTo(page: Page, n: string) {
  await place(page).click();
  const ask = page.getByRole('dialog', { name: 'Go to image' });
  await ask.getByRole('textbox').fill(n);
  await ask.getByRole('button', { name: 'Go', exact: true }).click();
  await expect(ask).toHaveCount(0);
}
const shown = (page: Page) => panel(page).locator('img[data-main]').getAttribute('src');

test('the side panel says where the image is in the list, as the arrows walk; a number typed goes there', async ({ page }) => {
  await page.goto('/#tab=gallery');
  await page.locator('[data-i]').nth(2).click();
  await expect(place(page)).toHaveText('3/28');
  await page.keyboard.press('ArrowRight');
  await expect(place(page)).toHaveText('4/28');
  await page.keyboard.press('ArrowLeft');
  await page.keyboard.press('ArrowLeft');
  await expect(place(page)).toHaveText('2/28');
  const second = await shown(page);
  await goTo(page, '20');
  await expect(place(page)).toHaveText('20/28');
  await expect(page.locator('[data-i="19"]')).toBeInViewport();
  await goTo(page, '2');
  await expect(place(page)).toHaveText('2/28');
  expect(await shown(page)).toBe(second);  // back where it was
  await goTo(page, '9999');
  await expect(place(page)).toHaveText('28/28');  // the last there is
  await panel(page).getByRole('button', { name: 'Full screen' }).click();
  await expect(place(page)).toBeVisible();  // in full screen too
});

test('the place counts across pages of whole rows', async ({ page, request }) => {
  for (const key of ['gallery.pages.min_rows', 'gallery.pages.min_images']) await request.put('/api/prefs', { data: { key, value: 1 } });
  await page.goto('/#tab=gallery');
  await page.getByLabel('Group by').first().click();
  await page.getByRole('option', { name: /^cfg$/i }).click();
  await expect(page.getByText(/page 1 of/).first()).toBeVisible();
  const on = await page.locator('[data-i]').count();
  await page.locator('[data-i]').last().click();
  await expect(place(page)).toHaveText(`${on}/28`);
  await page.keyboard.press('ArrowRight');  // the next page's first
  await expect(place(page)).toHaveText(`${on + 1}/28`);
  await goTo(page, '1');
  await expect(place(page)).toHaveText('1/28');
  await expect(page.getByText(/page 1 of/).first()).toBeVisible();
  for (let n = 2; n <= on + 2; n++) { await page.keyboard.press('ArrowRight'); await expect(place(page)).toHaveText(`${n}/28`); }
});

test('through stacks, each step of the arrows is one more', async ({ page }) => {
  await page.goto('/#tab=gallery');
  await page.getByRole('button', { name: 'Stack by' }).click();
  await page.getByRole('menuitemcheckbox', { name: 'CFG' }).click();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('menuitemcheckbox', { name: 'CFG' })).toBeHidden();
  await page.locator('button[title*=" variations: "]').first().waitFor();  // stacked
  await page.locator('[data-i="1"]').click();  // a card alone, after a stack of four
  await expect(place(page)).toHaveText('5/28');
  for (let n = 6; n <= 16; n++) { await page.keyboard.press('ArrowRight'); await expect(place(page)).toHaveText(`${n}/28`); }
});
