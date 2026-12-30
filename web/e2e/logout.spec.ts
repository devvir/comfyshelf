// Log out: the page is nobody's from then on, whatever is pressed, and the next sign-in is whoever signs in.
import { expect, test, menu } from './fixtures';

const PW = 'open sesame';
test.use({ serviceWorkers: 'allow' });  // as a browser has it

test.afterAll(async ({ request }) => {  // the page open again for the other tests
  await request.post('/api/access/sign-in', { data: { name: 'root', password: PW } });
  await request.put('/api/access/password', { data: { password: null, current: PW } });
});

test('Log out signs out, and stays signed out when another name is typed', async ({ page }) => {
  await page.request.put('/api/access/password', { data: { password: PW, current: null } });
  await page.request.post('/api/access/sign-in', { data: { name: 'root', password: PW } });
  await page.goto('/');
  await expect(page.getByRole('banner')).toBeVisible();
  await menu(page, 'Log out');
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible();
  expect((await (await page.request.get('/api/access')).json()).signed_in).toBe(false);
  // the browser fills in root's saved password; the name is clicked to type another. That click signed root back in
  await page.getByLabel('Password').fill(PW);
  await page.getByLabel('Name').click();
  await page.waitForTimeout(1500);
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible();
  expect((await (await page.request.get('/api/access')).json()).signed_in).toBe(false);
  await page.keyboard.type('nobody');  // the name was selected: typing replaces it
  await expect(page.getByLabel('Name')).toHaveValue('nobody');
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible();
  // Enter in the password signs in, as the button does
  await page.getByLabel('Password').fill(PW);
  await page.keyboard.press('Enter');
  await expect(page.getByRole('banner')).toBeVisible();
});
