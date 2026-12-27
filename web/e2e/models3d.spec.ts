// 3D models (extensions/models3d): a kind of file an extension adds. Listed under a Type of its own, with a picture of
// each on its card, turned by hand in the side panel, and made from a picture by New task.
import { readFileSync } from 'node:fs';
import { expect, test, type APIRequestContext, type Page } from './fixtures';

const cards = (page: Page) => page.locator('[data-gallery] [data-i]');

/** A 3D model added to the gallery as from a device, once it is filed: its id. */
async function aModel(request: APIRequestContext): Promise<number> {
  const added = await request.post('/api/images/add?name=box.glb', { data: readFileSync('e2e/files/box.glb'), headers: { 'content-type': 'application/octet-stream' } });
  expect(added.ok(), await added.text()).toBe(true);
  const { sha256 } = await added.json();
  let id: number | null = null;
  await expect.poll(async () => (id = (await (await request.get(`/api/images/added/${sha256}`)).json()).id), { timeout: 20_000 }).not.toBeNull();
  return id!;
}

test('a 3D model is in the gallery under its own type, and is turned by hand in the side panel', async ({ page, request }) => {
  const id = await aModel(request);
  await page.goto('/#tab=gallery');
  await page.getByRole('button', { name: '3D models', exact: true }).click();
  await expect(cards(page)).toHaveCount(1);
  const card = cards(page).first();
  await expect(card.getByLabel('3D model', { exact: true })).toHaveText('3D');  // its sign, as a video has its own
  await expect.poll(() => card.locator('img').evaluate((i: HTMLImageElement) => i.naturalWidth), { timeout: 30_000 }).toBeGreaterThan(100);  // a picture of the model
  await card.click();
  const panel = page.getByRole('complementary', { name: 'Details' }), model = panel.locator('[data-model]');
  await expect(model).toHaveAttribute('data-ready', 'true', { timeout: 30_000 });
  await expect(model).toHaveAttribute('data-triangles', '12');
  await expect(panel.locator('video')).toHaveCount(0);
  // what it is made of
  await expect(panel.getByText('Points', { exact: true })).toBeVisible();
  await expect(panel.getByText('Textures of 64 × 64 pixels')).toBeVisible();
  // the model itself is drawn, in its own colours
  const canvas = model.locator('canvas');
  const seen = async () => (await canvas.screenshot()).toString('base64');
  const colours = async () => page.evaluate(async src => {
    const im = new Image();
    im.src = src;
    await im.decode();
    const c = document.createElement('canvas');
    c.width = 64; c.height = 64;
    const g = c.getContext('2d')!;
    g.drawImage(im, 0, 0, 64, 64);
    const px = g.getImageData(0, 0, 64, 64).data;
    let yellow = 0, blue = 0;
    for (let i = 0; i < px.length; i += 4) { if (px[i] > px[i + 2] + 40) yellow += 1; if (px[i + 2] > px[i] + 40) blue += 1; }
    return { yellow, blue };
  }, `data:image/png;base64,${await seen()}`);
  await expect.poll(async () => (await colours()).yellow).toBeGreaterThan(100);
  expect((await colours()).blue).toBeGreaterThan(100);
  // dragged: seen from another side
  const before = await seen(), drawn = Number(await model.getAttribute('data-drawn'));
  const box = (await canvas.boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width / 2 + 120, box.y + box.height / 2 + 10, { steps: 6 });
  await page.mouse.up();
  await expect.poll(async () => Number(await model.getAttribute('data-drawn'))).toBeGreaterThan(drawn);
  await expect.poll(seen).not.toBe(before);
  // every way to see it has its control (a control under the pointer looks a little different: the model is what is compared)
  const turned = await seen();
  await model.getByRole('button', { name: 'Reset view' }).click();
  await expect.poll(seen).not.toBe(turned);
  await model.getByText('Plain', { exact: true }).click();
  await expect.poll(async () => { const c = await colours(); return c.yellow + c.blue; }).toBeLessThan(20);  // its shape alone
  await model.getByText('Textured', { exact: true }).click();
  await expect.poll(async () => (await colours()).yellow).toBeGreaterThan(100);
  // still, nothing is drawn: a model at rest costs nothing
  const rest = Number(await model.getAttribute('data-drawn'));
  await page.waitForTimeout(400);
  expect(Number(await model.getAttribute('data-drawn'))).toBe(rest);
  // not listed with the pictures
  await page.getByRole('button', { name: 'Images', exact: true }).click();
  await expect(cards(page).first()).toBeVisible();
  expect(await (await request.get('/api/images?kind=images&limit=500')).json().then((r: { items: { id: number }[] }) => r.items.some(i => i.id === id))).toBe(false);
});

test('a picture\'s menu makes a 3D model of it: New task opens for it, on the template made for that', async ({ page }) => {
  await page.route(/\/api\/needs$/, r => r.fulfill({ json: { missing: [], unknown: null } }));
  await page.goto('/#tab=gallery');
  await cards(page).first().click({ button: 'right' });
  await page.getByRole('menuitem', { name: 'Make a 3D model...' }).click();
  const win = page.getByRole('dialog', { name: /New task/ });
  await expect(win).toBeVisible();
  await expect(win.getByText('Image to 3D model').first()).toBeVisible();
  await expect(win.getByText('This workflow takes no prompt. The picture says what to make.')).toBeVisible();
  await expect(win.getByText('Read-only in this workflow')).toHaveCount(0);
});
