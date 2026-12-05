// Access: a password set in Settings, another browser signing in, other devices let in and out, the password removed.
import { expect, test } from '@playwright/test';

const PW = 'open sesame';

test.afterAll(async ({ request }) => {  // whatever happened, the page open again for the other tests
  await request.post('/api/access/sign-in', { data: { password: PW } });
  await request.put('/api/access/password', { data: { password: null, current: PW } });
});

test('a password: set, signed in elsewhere, removed; other devices let in and out', async ({ page, browser }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Settings' }).click();
  const settings = page.getByRole('dialog', { name: 'Settings' });
  await settings.getByRole('tab', { name: 'Access' }).click();
  await settings.getByLabel('New password', { exact: true }).fill(PW);
  await settings.getByLabel('New password again').fill(PW);
  await settings.getByRole('button', { name: 'Set' }).click();
  await expect(page.getByText('Password saved')).toBeVisible();
  await expect(settings.getByLabel('Current password')).toBeVisible();  // still signed in here

  const other = await browser.newContext({ storageState: { cookies: [], origins: [] } });
  const p2 = await other.newPage();
  await p2.goto('/');
  await expect(p2.getByRole('heading', { name: 'Sign in' })).toBeVisible();
  await p2.getByLabel('Password').fill('nope');
  await p2.getByRole('button', { name: 'Sign in' }).click();
  await expect(p2.getByText('wrong password')).toBeVisible();
  await p2.getByLabel('Password').fill(PW);
  await p2.getByRole('button', { name: 'Sign in' }).click();
  await expect(p2.getByRole('heading', { name: 'What will you make?' })).toBeVisible();
  await other.close();

  await settings.getByRole('switch', { name: 'Allow other devices' }).click({ force: true });
  await page.getByRole('dialog', { name: 'Allow access from other devices?' }).getByRole('button', { name: 'Allow' }).click();
  await expect(settings.getByText('http://shelfbox:8865')).toBeVisible({ timeout: 10_000 });
  await settings.getByRole('switch', { name: 'Allow other devices' }).click({ force: true });
  await expect(settings.getByText('http://shelfbox:8865')).toBeHidden({ timeout: 10_000 });

  await settings.getByLabel('Current password').fill(PW);
  await settings.getByRole('button', { name: 'Remove' }).click();
  await expect(page.getByText('Password removed')).toBeVisible();
  await expect(settings.getByLabel('Current password')).toHaveCount(0);
});
