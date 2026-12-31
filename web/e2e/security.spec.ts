// Access: root's password set in Settings, another browser signing in by name, the page reaching other devices
// and back, a user added with a one-time password who sets their own and sees their own space, a shared space
// given to them, the password removed.
import { expect, test, menu } from './fixtures';

const PW = 'open sesame';

test.afterAll(async ({ request }) => {  // whatever happened, the page open again for the other tests
  await request.post('/api/access/sign-in', { data: { name: 'root', password: PW } });
  await request.put('/api/access/reach', { data: { level: 'local' } });
  await request.put('/api/access/password', { data: { password: null, current: PW } });
});

test('root\'s password, other devices, a user with a space of their own, a shared space', async ({ page, browser }) => {
  test.setTimeout(120_000);  // a long walk: password, reach, Tailscale, users, spaces (twice as long on a busy runner)
  const BEA = `Bea${Date.now() % 10000}`;  // a new user each run (the database stays)
  await page.goto('/');
  await menu(page, 'Settings');
  const settings = page.getByRole('dialog', { name: 'Settings' });
  await settings.getByRole('tab', { name: 'Access' }).click();
  await settings.getByLabel('New password', { exact: true }).fill(PW);
  await settings.getByLabel('New password again').fill(PW);
  await settings.getByRole('button', { name: 'Set' }).click();
  await expect(page.getByText('Password saved')).toBeVisible();
  await expect(settings.getByLabel('Current password')).toBeVisible();  // still signed in here
  const ts = settings.getByRole('switch', { name: 'Tailscale' });  // HTTPS on the tailnet: sign in once, then its address
  await ts.click({ force: true });
  await expect(settings.getByRole('button', { name: 'Sign this machine in to Tailscale' })).toBeVisible();
  await expect(settings.getByText('https://comfyshelf.tail-e2e.ts.net')).toBeVisible({ timeout: 15_000 });
  await ts.click({ force: true });
  await expect(ts).not.toBeChecked({ timeout: 10_000 });

  const other = await browser.newContext({ storageState: { cookies: [], origins: [] } });
  const p2 = await other.newPage();
  await p2.goto('/');
  await expect(p2.getByRole('heading', { name: 'Sign in' })).toBeVisible();
  await p2.getByLabel('Password').fill('nope');
  await p2.getByRole('button', { name: 'Sign in' }).click();
  await expect(p2.getByText('The name or the password is wrong.')).toBeVisible();
  await p2.getByLabel('Password').fill(PW);
  await p2.getByRole('button', { name: 'Sign in' }).click();
  await expect(p2.getByRole('heading', { name: 'What will you generate?' })).toBeVisible();
  await other.close();

  await settings.getByLabel('Reach').click();  // other devices
  await page.getByRole('option', { name: 'The local network' }).click();
  await expect(settings.getByText('http://shelfbox:8865')).toBeVisible({ timeout: 15_000 });
  await settings.getByLabel('Reach').click();
  await page.getByRole('option', { name: 'This machine only' }).click();
  await expect(settings.getByText('http://shelfbox:8865')).toBeHidden({ timeout: 10_000 });

  // a user: a one-time password, shown once
  await settings.getByRole('tab', { name: 'Users' }).click();
  await settings.getByLabel("New user's name").fill(BEA);
  await settings.getByRole('heading', { name: 'Users' }).click();  // leaving the name adds nobody: the button does, or Enter
  await page.waitForTimeout(300);
  await expect(page.getByRole('dialog', { name: `${BEA}'s password` })).toHaveCount(0);
  await settings.getByRole('button', { name: 'Add user' }).click();
  const shown = page.getByRole('dialog', { name: `${BEA}'s password` });
  // hidden until asked for (someone may be looking), then whole, on a line of its own; the button copies it and nothing else
  await expect(shown.getByLabel('Password', { exact: true })).toHaveText(/^•+$/);
  expect(await shown.textContent()).not.toMatch(/[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}/);
  await page.context().grantPermissions(['clipboard-read', 'clipboard-write']);
  await shown.getByRole('button', { name: 'Copy the password' }).click();
  const once = await page.evaluate(() => navigator.clipboard.readText());
  expect(once).toMatch(/^[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}$/);
  await shown.getByRole('button', { name: 'Show the password' }).click();
  await expect(shown.getByLabel('Password', { exact: true })).toHaveText(once);
  await shown.getByRole('button', { name: 'Done' }).click();
  const users = settings.getByRole('table').first();
  await expect(users.getByRole('row', { name: new RegExp(BEA) })).toContainText('not signed in yet');
  const FAMILY = `Family${Date.now() % 10000}`;
  await settings.getByLabel("New space's name").fill(FAMILY);
  await settings.getByRole('button', { name: 'Add space' }).click();
  await settings.getByRole('switch', { name: `${BEA} in ${FAMILY}` }).click({ force: true });
  await expect(users.getByRole('row', { name: new RegExp(BEA) })).toContainText(FAMILY);

  const beas = await browser.newContext({ storageState: { cookies: [], origins: [] } });
  const p3 = await beas.newPage();
  await p3.goto('/');
  await p3.getByLabel('Name').fill(BEA.toLowerCase());
  await p3.getByLabel('Password').fill(once);
  await p3.getByRole('button', { name: 'Sign in' }).click();
  await expect(p3.getByRole('heading', { name: `Welcome, ${BEA}` })).toBeVisible();  // her own password first
  await p3.getByLabel('New password').fill('bea-is-me');
  await p3.getByLabel('Again').fill('bea-is-me');
  await p3.getByRole('button', { name: 'Set password' }).click();
  await expect(p3.getByRole('heading', { name: 'What will you generate?' })).toBeVisible();
  await p3.getByRole('tab', { name: /Gallery/ }).click();
  await expect(p3.getByText('No images yet')).toBeVisible();  // her space, empty; root's images are not hers
  await p3.getByRole('button', { name: 'Switch space' }).click();
  await expect(p3.getByRole('menu').getByText('View as')).toHaveCount(0);  // root's alone
  await p3.getByRole('menuitem', { name: FAMILY }).click();
  await p3.getByRole('banner').getByRole('button', { name: 'Menu' }).click();  // what is root's is not in her menu; Log out is
  await expect(p3.getByRole('menu').getByRole('menuitem')).toHaveText(['Tools', 'Library', 'Settings', 'Shortcuts', 'Documentation', 'Log out']);
  await p3.keyboard.press('Escape');
  await expect(p3.getByRole('button', { name: 'Switch space' })).toContainText(FAMILY);
  await menu(p3, 'Settings');
  await expect(p3.getByRole('dialog', { name: 'Settings' }).getByRole('tab', { name: 'Users' })).toHaveCount(0);  // root's
  await p3.keyboard.press('Escape');
  await p3.getByRole('tab', { name: 'Explore' }).click();  // she browses models; downloading is root's to allow
  await p3.getByTitle('Street Realism XL').click();
  await expect(p3.getByText('street_realism_v4.safetensors')).toBeVisible();
  await expect(p3.getByRole('button', { name: 'Download', exact: true })).toHaveCount(0);
  await settings.getByRole('switch', { name: `${BEA}: Downloads` }).click({ force: true });
  await expect(settings.getByRole('switch', { name: `${BEA}: Downloads` })).toBeChecked();
  await p3.reload();
  await p3.getByTitle('Street Realism XL').click();
  await expect(p3.getByRole('button', { name: 'Download', exact: true })).toBeVisible();
  await beas.close();

  await settings.getByRole('tab', { name: 'Access' }).click();
  await settings.getByLabel('Current password').fill(PW);
  await settings.getByRole('button', { name: 'Remove' }).click();
  await expect(page.getByText('Password removed')).toBeVisible();
  await expect(settings.getByLabel('Current password')).toHaveCount(0);

  // a creation moves to another space of yours: root has its own and the shared ones (never another user's own)
  await page.keyboard.press('Escape');
  await expect(settings).toBeHidden();
  await page.getByRole('tab', { name: /Gallery/ }).first().click();
  await page.locator('[data-i]').first().click({ button: 'right' });
  await page.getByRole('menuitem', { name: 'Move to space' }).hover();
  await expect(page.getByRole('menuitem', { name: BEA })).toHaveCount(0);
  await page.getByRole('menuitem', { name: FAMILY }).click();
  await expect(page.getByText(`1 image moved to ${FAMILY}.`)).toBeVisible();
  // each space has its own place in the page: one left is found again on the tab it was left on. A tab on something
  // of the space left (a movie) is not shown in another: that one opens on Start, unless it was left somewhere
  const tab = (name: RegExp) => page.getByRole('tab', { name }).first();
  const to = async (space: string) => { await page.getByRole('button', { name: 'Switch space' }).click(); await page.getByRole('menuitem', { name: space, exact: true }).click(); };
  await to(FAMILY);
  await expect(tab(/Gallery/)).toHaveAttribute('aria-selected', 'true');  // not been here: the tab the page was on, which every space has
  await expect(page.locator('[data-i]')).toHaveCount(1);
  await to('root');
  await page.getByRole('button', { name: 'Movies' }).click();            // root's movies, in a tab of root's space
  await expect(page.getByRole('button', { name: 'New movie' }).first()).toBeVisible();
  await to(FAMILY);
  await expect(tab(/Gallery/)).toHaveAttribute('aria-selected', 'true');  // where Family was left, not root's Movies tab
  await expect(page.locator('[data-i]')).toHaveCount(1);
  await to('root');
  await expect(page.getByRole('button', { name: 'New movie' }).first()).toBeVisible();  // and root's is where root's was left
  await tab(/Gallery/).click();
  await to(FAMILY);
  await page.locator('[data-i]').first().click({ button: 'right' });
  await page.getByRole('menuitem', { name: 'Move to space' }).hover();
  await page.getByRole('menuitem', { name: 'root', exact: true }).click();
  await expect(page.getByText('1 image moved to root.')).toBeVisible();
  await expect(page.getByText('No images yet')).toBeVisible();
  await page.getByRole('button', { name: 'Switch space' }).click();
  await page.getByRole('menuitem', { name: 'root', exact: true }).click();
});
