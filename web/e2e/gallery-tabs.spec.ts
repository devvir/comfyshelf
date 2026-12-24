// The gallery's tabs: each tab's menu (Rename, Name by what it shows, New tab, Close, Close the other tabs), the
// middle click, and the name a tab takes from what it shows. app.spec.ts has the tabs' own views and Back.
import { expect, test, type Page } from './fixtures';

test.beforeEach(async ({ page }) => {
  page.on('dialog', d => { throw new Error(`native ${d.type()} dialog: ${d.message()}`); });
  page.on('pageerror', e => { throw e; });
  await page.goto('/');
  await expect(page.getByText('28 images', { exact: true })).toBeVisible();
});

const strip = (page: Page) => page.getByRole('tablist', { name: 'Gallery tabs' });
const tabs = (page: Page) => strip(page).getByRole('tab');
const menu = (page: Page) => page.getByRole('menu').first();
const search = (page: Page) => page.getByPlaceholder('Search prompt, path or #hash');

test("a tab's menu: Rename keeps the name given whatever it shows, until Name by what it shows", async ({ page }) => {
  await expect(tabs(page).first()).toHaveText(/All images/);
  await tabs(page).first().click({ button: 'right' });
  await expect(menu(page).getByRole('menuitem', { name: 'Close', exact: true })).toHaveCount(0);  // the only tab: not closed
  await expect(menu(page).getByRole('menuitem', { name: 'Name by what it shows' })).toHaveCount(0);  // no name given yet
  await menu(page).getByRole('menuitem', { name: 'Rename...' }).click();
  const ask = page.getByRole('dialog', { name: 'Rename tab' });
  await expect(ask.getByLabel('Name')).toHaveValue('All images');
  await ask.getByLabel('Name').fill('Cafe shots');
  await ask.getByRole('button', { name: 'Rename' }).click();
  await expect(tabs(page).first()).toHaveText(/Cafe shots/);
  await search(page).fill('cafe');
  await expect(page.getByText('28 images', { exact: true })).toHaveCount(0);  // the search is in use
  await expect(tabs(page).first()).toHaveText(/Cafe shots/);  // the name given stays
  await page.reload();
  await expect(tabs(page).first()).toHaveText(/Cafe shots/);
  await tabs(page).first().click({ button: 'right' });
  await menu(page).getByRole('menuitem', { name: 'Name by what it shows' }).click();
  await expect(tabs(page).first()).toHaveText(/cafe/);
  // Esc on the question: the name stays
  await tabs(page).first().click({ button: 'right' });
  await menu(page).getByRole('menuitem', { name: 'Rename...' }).click();
  await ask.getByLabel('Name').fill('Not taken');
  await page.keyboard.press('Escape');
  await expect(ask).toBeHidden();
  await expect(tabs(page).first()).toHaveText(/cafe/);
});

test("a tab's menu: New tab, Close, and Close the other tabs; a middle click closes a tab", async ({ page }) => {
  await tabs(page).first().click({ button: 'right' });
  await menu(page).getByRole('menuitem', { name: 'New tab' }).click();
  await expect(tabs(page)).toHaveCount(2);
  await expect(tabs(page).nth(1)).toHaveAttribute('aria-selected', 'true');
  await strip(page).getByRole('button', { name: 'New tab (Alt+N)' }).click();
  await strip(page).getByRole('button', { name: 'New tab (Alt+N)' }).click();
  await expect(tabs(page)).toHaveCount(4);
  await tabs(page).nth(3).click({ button: 'middle' });
  await expect(tabs(page)).toHaveCount(3);
  await tabs(page).nth(1).click();
  await search(page).fill('walking');
  await tabs(page).nth(1).click({ button: 'right' });
  await menu(page).getByRole('menuitem', { name: 'Close the other tabs' }).click();
  await expect(tabs(page)).toHaveCount(1);
  await expect(tabs(page).first()).toHaveText(/walking/);  // the one kept is the one whose menu it was
  await expect(search(page)).toHaveValue('walking');
  await strip(page).getByRole('button', { name: 'New tab (Alt+N)' }).click();
  await tabs(page).first().click({ button: 'right' });
  await menu(page).getByRole('menuitem', { name: 'Close', exact: true }).click();
  await expect(tabs(page)).toHaveCount(1);
  await expect(strip(page).getByRole('button', { name: /^Close/ })).toHaveCount(0);
});

test('a tab is named by its first filter when it has no search', async ({ page }) => {
  const side = page.getByRole('complementary').first();
  await side.getByLabel('Search model').click();
  await side.getByRole('option', { name: /cyberrealisticXL_v60/ }).click();
  await expect(tabs(page).first()).toHaveText(/cyberrealisticXL_v60/);
  await side.getByRole('button', { name: /Remove cyberrealisticXL_v60/ }).click();
  await expect(tabs(page).first()).toHaveText(/All images/);
});
