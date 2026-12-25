// Another user's own space, as root sees it: the images and videos can be looked at and deleted, and nothing else
// in it changes (app/may.py, adds). The page offers nothing the server would refuse there.
import { expect, test, type APIRequestContext, type Browser, type Page } from './fixtures';

test.beforeEach(async ({ page }) => {
  page.on('dialog', d => { throw new Error(`native ${d.type()} dialog: ${d.message()}`); });
  page.on('pageerror', e => { throw e; });
});

/** A user of their own, signed in through a context of theirs, with one image they made in their space. */
async function userWithAnImage(request: APIRequestContext, browser: Browser): Promise<string> {
  const name = `Dana${Date.now() % 100000}`;
  const made = await (await request.post('/api/users', { data: { name } })).json();
  const theirs = await browser.newContext({ storageState: { cookies: [], origins: [] } });
  const r = theirs.request;
  expect((await r.post('/api/access/sign-in', { data: { name, password: made.password } })).ok()).toBe(true);
  expect((await r.put('/api/access/password', { data: { password: 'dana-is-me' } })).ok()).toBe(true);
  await request.post('/api/test/engine?paused=false&seconds=0.1');
  const q = await r.post('/api/gen/submit', { data: { blank: true, prompt: { positive: 'a red kite over a beach' }, seed_mode: 'list', seed_spec: '61001' } });
  expect(q.ok(), await q.text()).toBe(true);
  await expect.poll(async () => (await (await r.get('/api/images', { params: { limit: 5 } })).json()).items.filter((x: { making: string | null }) => !x.making).length,
    { timeout: 30_000 }).toBe(1);
  await theirs.close();
  return name;
}
async function into(page: Page, name: string) {
  await page.goto('/#tab=gallery');
  await page.getByRole('button', { name: 'Switch space' }).click();
  await expect(page.getByRole('menu').getByText('View as')).toBeVisible();  // other users' own spaces: root's alone
  await page.getByRole('menuitem', { name: `${name}'s space` }).click();
  await expect(page.getByRole('button', { name: 'Switch space' })).toContainText('(view and delete)');
  await expect(page.getByText('1 image', { exact: true })).toBeVisible();
}

test("root in another user's space: the image's menu, the side panel, the keys and the selection bar offer nothing that changes it", async ({ page, request, browser }) => {
  const name = await userWithAnImage(request, browser);
  await into(page, name);
  const card = page.locator('[data-gallery] [data-i]').first();
  await card.click({ button: 'right' });
  const menu = page.getByRole('menu').first();
  await expect(menu.getByRole('menuitem', { name: 'Move to trash...' })).toBeVisible();  // deleting is root's to do
  await expect(menu.getByRole('menuitem', { name: 'Open full size' })).toBeVisible();
  for (const absent of ['New task...', 'Enhance', 'Inspect...', 'Attributes...']) await expect(menu.getByRole('menuitem', { name: absent, exact: true })).toHaveCount(0);
  await page.keyboard.press('Escape');
  // the selection bar (the right click selected it): no New task
  const bar = page.getByRole('toolbar', { name: 'Selection' });
  await expect(bar.getByText('1 selected')).toBeVisible();
  await expect(bar.getByRole('button', { name: 'New task...' })).toHaveCount(0);
  await page.keyboard.press('Escape');
  // the side panel: no New task, and the stars are shown, not given
  await card.click({ position: { x: 24, y: 24 } });
  const panel = page.getByRole('complementary', { name: 'Details' });
  await expect(panel.locator('img[data-main]')).toBeVisible();
  await expect(panel.getByRole('button', { name: 'New task...' })).toHaveCount(0);
  await expect(panel.getByRole('group', { name: 'Stars' }).locator('button')).toHaveCount(0);
  // the keys: no stars, no New task, and nothing refused by the server to say sorry for
  await page.keyboard.press('3');
  await page.keyboard.press(' ');
  await expect(page.getByRole('dialog', { name: /New task/ })).toHaveCount(0);
  await expect(page.getByText(/This space belongs to/)).toHaveCount(0);
  const it = (await (await request.get('/api/images', { params: { limit: 1 } })).json()).items[0];
  expect(it.stars).toBe(0);
  await page.getByRole('button', { name: 'Switch space' }).click();  // back in root's own
  await page.getByRole('menuitem', { name: /^root/ }).click();
  await expect(page.getByText('28 images', { exact: true })).toBeVisible();
});

test("root deletes an image in another user's space: asked first, then it is in the trash", async ({ page, request, browser }) => {
  const name = await userWithAnImage(request, browser);
  await into(page, name);
  await page.locator('[data-gallery] [data-i]').first().click({ button: 'right' });
  await page.getByRole('menu').first().getByRole('menuitem', { name: 'Move to trash...' }).click();
  await page.getByRole('dialog', { name: 'Move 1 image to the trash?' }).getByRole('button', { name: 'Move to trash' }).click();
  await expect(page.getByText('1 image moved to the trash.')).toBeVisible({ timeout: 15_000 });  // a toast: shown once the server answers
  await expect(page.getByText('No images yet', { exact: false })).toBeVisible();
});
