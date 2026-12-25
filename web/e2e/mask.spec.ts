// A picture for a node that loads one: uploaded, dropped on the node, and a mask painted on it (canvas.spec.ts has the
// first upload and the first mask, down to the saved pixels). Here: the rest of the mask editor's controls.
import { expect, settledBox, test, type Locator, type Page } from './fixtures';

test.beforeEach(async ({ page }) => {
  page.on('pageerror', e => { throw e; });
  await page.goto('/');
  await page.evaluate(() => localStorage.removeItem('comfyshelf-canvas'));
  await page.goto('/#tab=canvas');
});

/** A plain picture of this size, as the browser makes one. */
const picture = (page: Page, side = 64) => page.evaluate(async n => {
  const c = document.createElement('canvas'); c.width = c.height = n;
  const g = c.getContext('2d')!; g.fillStyle = '#3a7'; g.fillRect(0, 0, n, n);
  const b = await new Promise<Blob>(r => c.toBlob(x => r(x!), 'image/png'));
  return [...new Uint8Array(await b.arrayBuffer())];
}, side).then(a => Buffer.from(a));

/** A Load Image node on an empty canvas, with a picture in it. */
async function loaded(page: Page, name: string): Promise<Locator> {
  await page.getByRole('button', { name: 'Add node' }).first().click();
  await page.getByPlaceholder('Search nodes').fill('load image');
  await page.getByRole('dialog').getByText('Load Image', { exact: true }).first().click();
  const node = page.locator('.react-flow__node-comfy').filter({ hasText: 'Load Image' }).first();
  await expect(node).toBeVisible();
  await settledBox(node);
  const chooser = page.waitForEvent('filechooser');
  await node.getByRole('button', { name: 'Upload...' }).click();
  await (await chooser).setFiles({ name: `${name}.png`, mimeType: 'image/png', buffer: await picture(page) });
  await expect(file(node)).toHaveValue(`${name}.png`);
  return node;
}
/** A name no earlier run on this server used: the engine keeps both files when a name is taken. */
const fresh = (name: string) => `${name}-${Date.now()}`;
const file = (node: Locator) => node.locator('input[aria-label="image"]');
const mask = (page: Page) => page.getByRole('dialog', { name: /^Mask/ });

/** How much of the picture the mask editor shows painted (red over it), from 0 to 1. */
const painted = (page: Page) => mask(page).locator('canvas').evaluate(el => {
  const c = el as HTMLCanvasElement, d = c.getContext('2d')!.getImageData(0, 0, c.width, c.height).data;
  let n = 0;
  for (let p = 0; p < d.length; p += 4) if (d[p] > d[p + 1]) n++;
  return n / (c.width * c.height);
});

async function stroke(page: Page) {
  const b = (await mask(page).locator('canvas').boundingBox())!;
  await page.mouse.move(b.x + b.width * 0.2, b.y + b.height / 2);
  await page.mouse.down();
  await page.mouse.move(b.x + b.width * 0.8, b.y + b.height / 2, { steps: 5 });
  await page.mouse.up();
}

test('a mask painted, rubbed out, cleared and painted again; saved, it is there to change when opened again', async ({ page }) => {
  const name = fresh('field'), node = await loaded(page, name);
  await node.getByRole('button', { name: 'Mask...' }).click();
  await expect.poll(() => painted(page)).toBe(0);
  await stroke(page);
  const once = await painted(page);
  expect(once).toBeGreaterThan(0.02);
  await mask(page).getByText('Eraser', { exact: true }).click();
  await stroke(page);
  expect(await painted(page)).toBeLessThan(once / 4);
  await mask(page).getByText('Brush', { exact: true }).click();
  await stroke(page);
  await mask(page).getByRole('button', { name: 'Clear' }).click();
  expect(await painted(page)).toBe(0);
  await stroke(page);
  await mask(page).getByRole('button', { name: 'Save' }).click();
  await expect(mask(page)).toHaveCount(0);
  await expect(file(node)).toHaveValue(`${name}-mask.png`);
  await node.getByRole('button', { name: 'Mask...' }).click();
  await expect.poll(() => painted(page)).toBeGreaterThan(0.02);  // the mask it has
  await mask(page).getByRole('button', { name: 'Cancel' }).click();  // nothing changed: nothing asked
  await expect(mask(page)).toHaveCount(0);
});

test('a mask painted and not saved: closing the window asks first, and the picture stays as it was', async ({ page }) => {
  const name = fresh('shore'), node = await loaded(page, name);
  await node.getByRole('button', { name: 'Mask...' }).click();
  await expect.poll(() => painted(page)).toBe(0);
  await stroke(page);
  const ask = page.getByRole('dialog', { name: 'Discard your changes?' });
  await mask(page).getByRole('button', { name: 'Cancel' }).click();
  await ask.getByRole('button', { name: 'Keep editing' }).click();
  await expect(ask).toHaveCount(0);
  expect(await painted(page)).toBeGreaterThan(0.02);
  await page.keyboard.press('Escape');
  await ask.getByRole('button', { name: 'Discard' }).click();
  await expect(mask(page)).toHaveCount(0);
  await expect(file(node)).toHaveValue(`${name}.png`);
});

test('a picture dropped on a node that loads one is uploaded and used', async ({ page }) => {
  const name = `${fresh('dropped')}.png`, node = await loaded(page, fresh('first')), bytes = [...await picture(page, 32)];
  const data = await page.evaluateHandle(([b, n]) => {
    const d = new DataTransfer();
    d.items.add(new File([new Uint8Array(b)], n, { type: 'image/png' }));
    return d;
  }, [bytes, name] as const);
  await node.locator('[data-title]').dispatchEvent('drop', { dataTransfer: data });
  await expect(file(node)).toHaveValue(name);
  await expect(node.locator(`img[alt="${name}"]`)).toBeVisible();
});
