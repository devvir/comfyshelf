// Tools > Prompts: picking prompts to name them.
import { expect, test } from './fixtures';

test('prompts are picked as in any list: Shift+click a range, Select all, and named together', async ({ page }) => {
  await page.goto('/#tab=tools&tool=prompts');
  const boxes = page.getByRole('checkbox', { name: /^Select #/ });
  await expect(boxes.first()).toBeVisible();
  expect(await boxes.count()).toBeGreaterThan(1);
  const picked = page.getByText(/^\d+ selected$/);
  await boxes.nth(0).click();
  await boxes.nth(1).click({ modifiers: ['Shift'] });  // from the last clicked to this one
  await expect(picked).toHaveText('2 selected');
  await boxes.nth(1).click();  // one off
  await expect(picked).toHaveText('1 selected');
  await boxes.nth(0).click({ modifiers: ['Shift'] });  // off, from the last clicked to this one
  await expect(picked).toHaveText('0 selected');
  await page.getByRole('checkbox', { name: 'Select all in this list' }).first().click();  // a list's own: its header
  await expect(boxes.nth(0)).toBeChecked(); await expect(boxes.nth(1)).toBeChecked();
  await page.getByRole('checkbox', { name: 'Select all in this list' }).first().click();
  await expect(picked).toHaveText('0 selected');
  await page.getByRole('button', { name: 'Select all' }).click();
  await expect(picked).toHaveText(/^\d+ selected$/);
  await expect(page.getByRole('button', { name: 'Select none' })).toBeVisible();
  await page.getByRole('button', { name: 'Select none' }).click();
  await expect(picked).toHaveText('0 selected');
  await expect(page.getByLabel('New name for the selected prompts').first()).toHaveAttribute('placeholder', 'New name');
});
