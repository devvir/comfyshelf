// The Explore tab: models at the sites (tests/e2e_server.py stands in for them), a model's window with its trigger
// words, files and pictures, and a download into the models folder.
import { expect, test } from '@playwright/test';

test.beforeEach(async ({ page }) => {
  page.on('dialog', d => { throw new Error(`native ${d.type()} dialog: ${d.message()}`); });
  page.on('pageerror', e => { throw e; });
  await page.goto('/');
  await page.getByRole('tab', { name: 'Explore' }).click();
});

test('models browsed, one opened, its file downloaded', async ({ page }) => {
  await expect(page.getByTitle('Cafe Style')).toBeVisible();
  await expect(page.getByTitle('Street Realism XL')).toContainText('2.1M');
  await page.getByLabel('Search models').fill('street');
  await page.getByLabel('Search models').press('Enter');
  await expect(page.getByTitle('Cafe Style')).toHaveCount(0);
  await page.getByLabel('Search models').fill('');
  await page.getByTitle('Cafe Style').click();

  const model = page.getByRole('dialog', { name: 'Cafe Style' });
  await expect(model.getByText('cafestyle')).toBeVisible();
  await expect(model.getByText('cafe_style_v2.safetensors')).toBeVisible();
  await model.getByTitle('How it was made').first().click();  // a picture, and what made it
  await expect(model.getByText('a quiet cafe, morning light')).toBeVisible();

  await model.getByLabel('Version').click();  // an older version: its file is in the models folder already
  await page.getByRole('option', { name: /v1/ }).click();
  await expect(model.getByText('cafe_style_v1.safetensors')).toBeVisible();
  await expect(model.getByText('Installed')).toBeVisible();
  await expect(model.getByRole('button', { name: 'Download', exact: true })).toHaveCount(0);

  await model.getByLabel('Version').click();
  await page.getByRole('option', { name: /v2/ }).click();
  await model.getByRole('button', { name: 'Download', exact: true }).click();
  await expect(model.getByText('Installed')).toBeVisible({ timeout: 10_000 });  // arrived
  await page.keyboard.press('Escape');
  await page.getByRole('button', { name: /Downloads/ }).click();
  await expect(page.getByTitle('loras/cafe_style_v2.safetensors')).toBeVisible();
});

test('the other site', async ({ page }) => {
  await page.getByText('Hugging Face', { exact: true }).click();
  await page.getByTitle('flux-dev').click();
  const model = page.getByRole('dialog', { name: 'flux-dev' });
  await expect(model.getByText('Needs an account')).toBeVisible();
  await expect(model.getByText('flux1-dev.safetensors')).toBeVisible();
});

test('on a phone', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByTitle('Cafe Style').click();
  const box = await page.getByRole('dialog', { name: 'Cafe Style' }).boundingBox();
  expect(box!.width).toBe(390);  // the model fills the screen
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});
