// The Settings window: its pages, a change saved at once and used by the app, Auto putting the default back, a
// change the server refuses, and the Tools search over a page of settings.
import { expect, test, type Page, menu } from './fixtures';

test.beforeEach(async ({ page }) => {
  page.on('dialog', d => { throw new Error(`native ${d.type()} dialog: ${d.message()}`); });
  page.on('pageerror', e => { throw e; });
  await page.goto('/');
  await expect(page.getByText('28 images', { exact: true })).toBeVisible();
});

const settings = (page: Page) => page.getByRole('dialog', { name: 'Settings' });
async function openPage(page: Page, name: string) {
  await menu(page, 'Settings');
  await settings(page).getByRole('tab', { name }).click();
}
/** A setting's row: its label and its field. */
const row = (page: Page, label: string) => settings(page).locator('[data-row], div').filter({ has: page.getByText(label, { exact: true }) }).filter({ has: page.getByRole('button', { name: 'Auto' }) }).last();

test('a number saved at once is what New task starts with; Auto puts the default back', async ({ page, request }) => {
  await openPage(page, 'New task');
  const count = settings(page).getByRole('textbox', { name: 'Random seeds' });
  await expect(count).toHaveValue('10');
  await count.fill('4');
  await count.press('Tab');  // a number is saved when it is left
  await expect(settings(page).getByText('Saved').first()).toBeVisible();
  await expect.poll(async () => (await (await request.get('/api/prefs')).json()).find((p: { key: string }) => p.key === 'new_task.seeds.random_count').value).toBe(4);
  await settings(page).getByRole('banner').getByRole('button').last().click();  // (Esc would first close the tip of the field the Tab reached)
  await expect(settings(page)).toBeHidden();
  await page.locator('[data-gallery] [data-i]').first().click({ button: 'right' });
  await page.getByRole('menu').first().getByRole('menuitem', { name: 'New task...' }).click();
  const task = page.getByRole('dialog', { name: /New task/ });
  await expect(task.getByLabel('How many random seeds')).toHaveValue('4');
  await task.getByRole('button', { name: 'Close', exact: true }).click();
  // Auto: the default again, and Auto itself is out of sight once nothing is changed
  await openPage(page, 'New task');
  const auto = row(page, 'Random seeds').getByRole('button', { name: 'Auto' });
  await expect(auto).toHaveAttribute('title', 'Back to 10');
  await auto.click();
  await expect(count).toHaveValue('10');
  await expect(auto).toBeHidden();
});

test('a switch shows its new state before the server answers; refused, it goes back and the reason is said', async ({ page }) => {
  await openPage(page, 'Gallery');
  const fill = settings(page).getByRole('switch', { name: 'Full screen fills the monitor' });
  await expect(fill).toBeChecked();
  let release!: () => void;
  const held = new Promise<void>(r => { release = r; });
  await page.route('**/api/prefs', async r => {
    if (r.request().method() !== 'PUT') return r.continue();
    await held;  // the server takes its time
    await r.fulfill({ status: 500, contentType: 'application/json', body: JSON.stringify({ detail: 'The settings file is read-only.' }) });
  });
  await fill.click({ force: true });
  await expect(fill).not.toBeChecked();  // at once
  release();
  await expect(fill).toBeChecked();  // refused: back as it was
  await expect(settings(page).getByText('The settings file is read-only.').first()).toBeVisible();
});

test('the pages of Settings: each opens its own settings; the window closes with Esc and with its close button', async ({ page }) => {
  await menu(page, 'Settings');
  const tabs = settings(page).getByRole('tab');
  for (const want of ['Library', 'Gallery', 'New task']) await expect(tabs.filter({ hasText: want }).first()).toBeVisible();  // (drawn as the window opens)
  await settings(page).getByRole('tab', { name: 'Gallery' }).click();
  await expect(settings(page).getByText('Full screen fills the monitor', { exact: true })).toBeVisible();
  await settings(page).getByRole('tab', { name: 'New task' }).click();
  await expect(settings(page).getByText('Random seeds', { exact: true })).toBeVisible();
  await expect(settings(page).getByText('Full screen fills the monitor', { exact: true })).toBeHidden();
  await page.keyboard.press('Escape');
  await expect(settings(page)).toBeHidden();
  await menu(page, 'Settings');
  await settings(page).getByRole('banner').getByRole('button').last().click();
  await expect(settings(page)).toBeHidden();
});

test('a page of settings in Tools narrows with the Tools search, and says when nothing matches', async ({ page }) => {
  await menu(page, 'Tools');
  await page.getByRole('navigation', { name: 'Sections' }).getByText('Auto enhance').click();
  const main = page.locator('main');
  await expect(main.getByRole('combobox', { name: 'Preset' })).toBeVisible();
  const find = page.getByPlaceholder(/Search/).first();
  await find.fill('zzz no setting has these words');
  await expect(main.getByText('No setting matches the search.')).toBeVisible();
  await find.fill('');
  await expect(main.getByRole('combobox', { name: 'Preset' })).toBeVisible();
});

test('Extensions: containers being set up are said, and one that could not be started says why and is tried again', async ({ page }) => {
  let how = { containers: 'failed', containers_error: 'Its containers could not be built or started.' as string | null }, asked = 0;
  await page.route(/\/api\/extensions$/, async r => {
    const all = await (await r.fetch()).json();
    await r.fulfill({ json: all.map((e: { id: string }) => e.id === 'editor' ? { ...e, ...how } : e) });
  });
  await page.route('**/api/extensions/editor/containers', r => { asked++; how = { containers: 'starting', containers_error: null }; return r.fulfill({ json: { ok: true } }); });
  await page.reload();
  await openPage(page, 'Extensions');
  await expect(settings(page).getByText('Its containers could not be built or started.')).toBeVisible();
  await settings(page).getByRole('button', { name: 'Try again' }).click();
  await expect(settings(page).getByText('Setting up its containers.')).toBeVisible();
  await expect(settings(page).getByRole('button', { name: 'Try again' })).toHaveCount(0);
  expect(asked).toBe(1);
});
