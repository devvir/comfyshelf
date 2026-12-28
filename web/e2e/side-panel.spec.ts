// The side panel of an image: its buttons (Previous, Next, More actions, Full screen, Close, New task, zoom),
// its keys, stars, the groups that fold, and the prompt's hash. The demo library is tests/e2e_server.py's.
import { expect, test, type APIRequestContext, type Page } from './fixtures';

test.beforeEach(async ({ page }) => {
  page.on('dialog', d => { throw new Error(`native ${d.type()} dialog: ${d.message()}`); });
  page.on('pageerror', e => { throw e; });
  await page.goto('/');
  await expect(page.getByText('28 images', { exact: true })).toBeVisible();
});

const cards = (page: Page) => page.locator('[data-gallery] [data-i]');
const panel = (page: Page) => page.getByRole('complementary', { name: 'Details' });
const pic = (page: Page) => panel(page).locator('img[data-main]');
const idOf = (src: string | null) => Number((src ?? '').match(/\/(?:thumb|file|preview)\/(\d+)/)?.[1]);
const shownId = async (page: Page) => idOf(await pic(page).getAttribute('src'));
const cardId = async (page: Page, i: number) => idOf(await cards(page).nth(i).locator('img').getAttribute('src'));
const open = async (page: Page, i: number) => { await cards(page).nth(i).click({ position: { x: 24, y: 24 } }); await expect(pic(page)).toBeVisible(); };

test('Previous and Next walk the gallery; Close and Esc close the panel', async ({ page }) => {
  await open(page, 1);
  const [a, b, c] = [await cardId(page, 0), await cardId(page, 1), await cardId(page, 2)];
  await expect.poll(() => shownId(page)).toBe(b);
  await panel(page).getByRole('button', { name: 'Next' }).click();
  await expect.poll(() => shownId(page)).toBe(c);
  await expect(cards(page).nth(2)).toHaveAttribute('data-current', 'true');  // the gallery follows
  await panel(page).getByRole('button', { name: 'Previous' }).click();
  await panel(page).getByRole('button', { name: 'Previous' }).click();
  await expect.poll(() => shownId(page)).toBe(a);
  await page.keyboard.press('ArrowRight');  // the arrows do the same
  await expect.poll(() => shownId(page)).toBe(b);
  await panel(page).getByRole('button', { name: 'Close', exact: true }).click();
  await expect(panel(page)).toHaveCount(0);
  await open(page, 0);
  await page.keyboard.press('Escape');
  await expect(panel(page)).toHaveCount(0);
});

test('Full screen: its button and F show the picture over the page; Esc and Exit full screen return to the panel, not out of it', async ({ page }) => {
  await open(page, 0);
  await panel(page).getByRole('button', { name: 'Full screen' }).click();
  await expect(panel(page)).toHaveAttribute('data-full', 'true');
  await panel(page).getByRole('button', { name: 'Exit full screen' }).first().click();
  await expect(panel(page)).not.toHaveAttribute('data-full', 'true');
  await expect(panel(page)).toBeVisible();
  await page.keyboard.press('f');
  await expect(panel(page)).toHaveAttribute('data-full', 'true');
  await page.keyboard.press('ArrowRight');  // the keys still walk the gallery
  await expect.poll(() => shownId(page)).toBe(await cardId(page, 1));
  await page.keyboard.press('Escape');
  await expect(panel(page)).not.toHaveAttribute('data-full', 'true');
  await expect(panel(page)).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(panel(page)).toHaveCount(0);
  // F with no panel open: the current card's, straight to full screen
  await cards(page).nth(3).click({ position: { x: 24, y: 24 } });
  await page.keyboard.press('Escape');
  await page.keyboard.press('f');
  await expect(panel(page)).toHaveAttribute('data-full', 'true');
  await expect.poll(() => shownId(page)).toBe(await cardId(page, 3));
});

test("stars: given in the panel or with the keys, the same number again takes them off, and the card shows them", async ({ page }) => {
  await open(page, 0);
  const stars = panel(page).getByRole('group', { name: 'Stars' }).locator('button');
  await stars.nth(2).click();
  await expect(stars.nth(2)).toHaveAttribute('data-on', 'true');
  await expect(stars.nth(3)).not.toHaveAttribute('data-on', 'true');
  await expect(cards(page).first().getByText('★★★')).toBeVisible();
  await page.keyboard.press('5');
  await expect(stars.nth(4)).toHaveAttribute('data-on', 'true');
  await page.keyboard.press('5');  // the same again: none
  await expect(stars.first()).not.toHaveAttribute('data-on', 'true');
  await stars.nth(1).click();
  await expect(stars.nth(1)).toHaveAttribute('title', 'Remove stars (2)');
  await stars.nth(1).click();
  await expect(stars.nth(1)).not.toHaveAttribute('data-on', 'true');
  // kept by the server
  await stars.nth(3).click();
  await page.reload();
  await open(page, 0);
  await expect(panel(page).getByRole('group', { name: 'Stars' }).locator('button').nth(3)).toHaveAttribute('data-on', 'true');
});

test('the zoom keys and buttons: in, out and back to fit', async ({ page }) => {
  await open(page, 0);
  const scale = () => pic(page).evaluate(el => { const t = getComputedStyle(el).transform; return t === 'none' ? 1 : new DOMMatrix(t).a; });
  const fit = await scale();
  await page.keyboard.press('+');
  await expect.poll(scale).toBeGreaterThan(fit);
  const bigger = await scale();
  await page.keyboard.press('-');
  await expect.poll(scale).toBeLessThan(bigger);
  await page.keyboard.press('+'); await page.keyboard.press('+');
  await page.keyboard.press('0');
  await expect.poll(scale).toBeCloseTo(fit, 2);
  // the same with the buttons on the picture
  await panel(page).getByRole('button', { name: 'Zoom in' }).click();
  await expect.poll(scale).toBeGreaterThan(fit);
  const zoomed = await scale();
  await panel(page).getByRole('button', { name: 'Zoom out' }).click();
  await expect.poll(scale).toBeLessThan(zoomed);
  await panel(page).getByRole('button', { name: 'Zoom in' }).click();
  await panel(page).getByRole('button', { name: 'Reset' }).click();
  await expect.poll(scale).toBeCloseTo(fit, 2);
});

test("the panel's New task button opens New task for the image, a double click on the picture shows it over the whole screen; More actions opens its menu", async ({ page }) => {
  await open(page, 0);
  await panel(page).getByRole('button', { name: 'New task...' }).click();
  const task = page.getByRole('dialog', { name: /New task/ });
  await expect(task.getByRole('radiogroup', { name: 'Seeds' })).toBeVisible();  // the window read and drawn (its Queue button's name follows the plan)
  await task.getByRole('button', { name: 'Close' }).click();
  await expect(task).toBeHidden();
  await pic(page).dblclick();  // a double click: over the whole screen and back, and no task opened
  await expect(page.getByRole('button', { name: 'Exit full screen', exact: true }).last()).toBeVisible();
  await pic(page).dblclick();
  await expect(page.getByRole('button', { name: 'Exit full screen', exact: true })).toHaveCount(0);
  await expect(task).toHaveCount(0);
  await panel(page).getByRole('button', { name: 'More actions' }).click();
  const menu = page.getByRole('menu').first();
  await expect(menu.getByRole('menuitem', { name: 'New task...' })).toBeVisible();
  await expect(menu.getByRole('menuitem', { name: 'Move to trash...' })).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.getByRole('menu')).toHaveCount(0);
  await expect(panel(page).getByRole('link', { name: 'Open in a new tab' })).toHaveAttribute('href', /\/file\/\d+/);
});

test("an image without metadata: New task is off in its panel, and the panel still shows the file", async ({ page, request }) => {
  const it = (await (await request.get('/api/images', { params: { limit: 100, meta: 'without' } })).json()).items[0];
  await page.getByRole('complementary').first().getByRole('button', { name: 'without', exact: true }).click();
  await expect(cards(page)).toHaveCount(1);
  await open(page, 0);
  await expect(panel(page).getByRole('button', { name: 'New task...' })).toBeDisabled();
  await panel(page).getByRole('button', { name: '▸ File' }).click();
  await expect(panel(page).getByText(it.path.split('/').pop()).first()).toBeVisible();
});

test("a group of the details folds, and stays folded for the next image and after a reload", async ({ page }) => {
  await open(page, 0);
  const toggle = panel(page).getByRole('button', { name: /^[▾▸] Model$/ });
  const body = panel(page).locator('section').filter({ has: page.getByRole('button', { name: /^[▾▸] Model$/ }) }).locator(':scope > div');
  await expect(toggle).toHaveAttribute('aria-expanded', 'true');
  await expect(body).toBeVisible();
  await toggle.click();
  await expect(toggle).toHaveAttribute('aria-expanded', 'false');
  await expect(body).toHaveCount(0);
  await page.keyboard.press('ArrowRight');
  await expect(toggle).toHaveAttribute('aria-expanded', 'false');
  await page.reload();
  await open(page, 0);
  await expect(toggle).toHaveAttribute('aria-expanded', 'false');
  await toggle.click();
  await expect(body).toBeVisible();
});

test("the prompt's hash shows that prompt's images", async ({ page, request }) => {
  await open(page, 0);
  const hash = panel(page).getByTitle('Show this prompt');
  const h = (await hash.textContent())!.slice(1);
  const n = await total(request, { prompt: h });
  await hash.click();
  await expect(page.getByText(`${n} images`, { exact: true })).toBeVisible();
});

async function total(request: APIRequestContext, params: Record<string, string>): Promise<number> {
  return (await (await request.get('/api/images', { params: { limit: 1, kind: 'images', meta: 'with', ...params } })).json()).total;
}

test("a file's name: its hash until it has one, edited where it is read, copied, found by the search, and taken away", async ({ page, request }) => {
  await open(page, 1);
  const id = await shownId(page), { sha256 } = await (await request.get(`/api/images/${id}`)).json();
  const row = panel(page).locator('[data-name]'), field = row.getByRole('textbox', { name: 'Name' });
  try {
    await expect(row).toContainText(sha256.slice(0, 16));
    await expect(row.getByRole('button', { name: 'Copy hash' })).toBeVisible();
    await row.getByText(sha256.slice(0, 16)).dblclick();
    await expect(field).toHaveValue('');
    await field.fill('Paula');
    await field.press('ArrowLeft');  // a key of the field's, not the gallery's
    await field.press('Enter');
    await expect(row).toContainText('Paula');
    await expect.poll(() => shownId(page)).toBe(id);
    // the button does the same; Escape leaves it as it was, and the panel open
    await row.getByRole('button', { name: 'Edit name' }).click();
    await expect(field).toHaveValue('Paula');
    await field.fill('Nobody'); await field.press('Escape');
    await expect(row).toContainText('Paula');
    await expect(row.getByRole('button', { name: 'Copy name' })).toBeVisible();
    const search = page.getByPlaceholder('Search name, prompt, path or #hash');
    await search.fill('paul');
    await expect(cards(page)).toHaveCount(1);
    await search.fill('');
    await row.getByRole('button', { name: 'Edit name' }).click();
    await field.fill(''); await field.press('Enter');
    await expect(row).toContainText(sha256.slice(0, 16));
  } finally { await request.put('/api/attributes/name/values', { data: { images: [id], value: null } }); }
});

test('full screen is for the picture: its buttons go after a moment with nothing done, and come back at the first move', async ({ page }) => {
  await open(page, 0);
  const exit = panel(page).getByRole('button', { name: 'Exit full screen' }).first(), tools = panel(page).locator('[data-ztools]');
  const seen = (l: typeof exit) => l.evaluate(el => { let n: Element | null = el, o = 1; while (n) { o *= Number(getComputedStyle(n).opacity); n = n.parentElement; } return o; });
  // not in the panel: there the buttons stay
  await page.mouse.move(600, 500);
  await page.waitForTimeout(3200);
  expect(await seen(tools)).toBe(1);
  await page.keyboard.press('f');
  await expect(panel(page)).toHaveAttribute('data-full', 'true');
  const where = (await panel(page).locator('img[data-main]').boundingBox())!, was = { ...where };
  await page.mouse.move(700, 500);
  await expect.poll(() => seen(exit)).toBe(1);
  await expect.poll(() => seen(exit), { timeout: 6000 }).toBe(0);     // nothing done: the buttons over the picture, and its zoom bar, are gone
  expect(await seen(tools)).toBe(0);
  expect(await panel(page).locator('img[data-main]').boundingBox()).toEqual(was);  // and the picture did not move for it
  await page.mouse.move(720, 520);
  await expect.poll(() => seen(exit)).toBe(1);                         // a move: back
  await exit.hover();
  await page.waitForTimeout(3200);
  expect(await seen(exit)).toBe(1);                                    // and not from under the pointer that rests on them
  await exit.click();
  await expect(panel(page)).not.toHaveAttribute('data-full', 'true');
});
