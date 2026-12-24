// The canvas: workflows opened (from an image, from a file), edited, saved, run on the stand-in engine.
import { readFileSync } from 'fs';
import { expect, reaches, settledBox, test, type Locator, type Page, type Route } from './fixtures';

/** A click on a number on a node, where it shows: the layer over it (for dragging) takes the click, as in ComfyUI. */
async function tap(field: Locator) {
  const b = (await field.boundingBox())!;
  await field.page().mouse.click(b.x + b.width / 2, b.y + b.height / 2);
}

test.beforeEach(async ({ page }) => {
  page.on('dialog', d => { throw new Error(`native ${d.type()} dialog: ${d.message()}`); });
  page.on('pageerror', e => { throw e; });
  await page.goto('/');
  await page.evaluate(() => localStorage.removeItem('comfyshelf-canvas'));
  await page.goto('/');
  await expect(page.getByText('28 images')).toBeVisible();
});

const nodes = (page: Page) => page.locator('.react-flow__node-comfy');
/** Open in canvas, from the menu open on a gallery card, and the workflow once the canvas has laid it out and fitted
 *  the view: its nodes stay where they are, so what a test does next lands on what it aims at. */
async function openInCanvas(page: Page) {
  await page.getByRole('menu').getByText('Open in canvas').click();
  await expect(page.getByRole('tab', { name: 'Canvas' })).toHaveAttribute('aria-selected', 'true', { timeout: 20_000 });  // the first after a reset reads the engine's nodes first
  await expect(nodes(page).first()).toBeVisible();
  await settledBox(nodes(page).first());
}
// a 1×1 PNG
const PNG = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==', 'base64');

const JOB = {
  '4': { class_type: 'CheckpointLoaderSimple', inputs: { ckpt_name: 'juggernautXL_ragnarok.safetensors' } },
  '5': { class_type: 'EmptyLatentImage', inputs: { width: 512, height: 512, batch_size: 1 } },
  '6': { class_type: 'CLIPTextEncode', inputs: { text: 'a lighthouse', clip: ['4', 1] } },
  '7': { class_type: 'CLIPTextEncode', inputs: { text: '', clip: ['4', 1] } },
  '3': { class_type: 'KSampler', inputs: { seed: 7, steps: 4, cfg: 2, sampler_name: 'euler', scheduler: 'normal', denoise: 1,
    model: ['4', 0], positive: ['6', 0], negative: ['7', 0], latent_image: ['5', 0] } },
  '8': { class_type: 'VAEDecode', inputs: { samples: ['3', 0], vae: ['4', 2] } },
  '9': { class_type: 'SaveImage', inputs: { filename_prefix: 'canvas', images: ['8', 0] } },
};

test('Ctrl+F on the canvas opens the node search', async ({ page }) => {
  await page.getByRole('tab', { name: 'Canvas' }).click();
  await page.keyboard.press('Control+f');
  await expect(page.getByPlaceholder('Search nodes')).toBeFocused();
  await page.keyboard.press('Escape');
  await expect(page.getByPlaceholder('Search nodes')).toHaveCount(0);
});

test('an image opens in the canvas; a node is added and the workflow saved', async ({ page }) => {
  await page.locator('[data-i]').first().click({ button: 'right' });
  await openInCanvas(page);
  await expect(nodes(page).filter({ hasText: 'KSampler' }).first()).toBeVisible();
  const before = await nodes(page).count();

  await page.getByRole('button', { name: 'Add node' }).click();
  const search = page.getByRole('dialog');
  await search.getByPlaceholder('Search nodes').fill('preview image');
  await page.keyboard.press('Enter');
  await expect(search).toBeHidden();
  await expect(nodes(page)).toHaveCount(before + 1);
  await expect(page.getByRole('tab', { name: /Untitled/ })).toHaveAttribute('aria-selected', 'true');
  await page.getByRole('button', { name: 'Undo' }).click();
  await expect(nodes(page)).toHaveCount(before);
  await page.keyboard.press('Control+y');
  await expect(nodes(page)).toHaveCount(before + 1);

  const load = nodes(page).filter({ hasText: 'Load Image' }).first();  // a file for it: uploaded, then shown
  const chooser = page.waitForEvent('filechooser');
  await load.getByRole('button', { name: 'Upload...' }).click();
  await (await chooser).setFiles({ name: 'mine.png', mimeType: 'image/png', buffer: PNG });
  await expect(load.locator('input[aria-label="image"]')).toHaveValue('mine.png');
  await expect(load.locator('img[alt="mine.png"]')).toBeVisible();
  await load.locator('[data-title]').click({ button: 'right' });  // its menu, as ComfyUI's: the picture opened, copied, saved
  const menu = page.getByRole('menu');
  await expect(menu.getByText('Open image')).toBeVisible();
  await expect(menu.getByText('Copy image')).toBeVisible();
  const download = page.waitForEvent('download');
  await menu.getByText('Save image').click();
  expect((await download).suggestedFilename()).toBe('mine.png');
  await load.getByRole('button', { name: 'Mask...' }).click();  // a mask painted: a copy of the image, transparent there
  const mask = page.getByRole('dialog');
  const box = (await mask.locator('canvas').boundingBox())!;
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down(); await page.mouse.move(box.x + box.width / 2 + 2, box.y + box.height / 2); await page.mouse.up();
  await mask.getByRole('button', { name: 'Save' }).click();
  await expect(load.locator('input[aria-label="image"]')).toHaveValue('mine-mask.png');
  // the picture is still there under the mask: transparent pixels keep their colours (a canvas made them black, and
  // the model drawing the part again saw a black hole)
  const { inflateSync } = await import('node:zlib');
  const shown = await load.locator('img[alt="mine-mask.png"]').getAttribute('src');
  const file = await (await page.request.get(shown!)).body(), w = file.readUInt32BE(16), h = file.readUInt32BE(20);
  let at = 8; const idat: Buffer[] = [];
  while (at < file.length) { const n = file.readUInt32BE(at), type = file.toString('latin1', at + 4, at + 8); if (type === 'IDAT') idat.push(file.subarray(at + 8, at + 8 + n)); at += 12 + n; }
  const raw = inflateSync(Buffer.concat(idat));
  let clear = 0, black = 0;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const p = y * (1 + w * 4) + 1 + x * 4;
    if (raw[p + 3] === 0) { clear++; if (raw[p] + raw[p + 1] + raw[p + 2] === 0) black++; }
  }
  expect(clear).toBeGreaterThan(0);
  expect(black).toBe(0);

  await load.click({ position: { x: 30, y: 12 } });
  await page.getByRole('button', { name: 'Edit', exact: true }).click();
  await page.getByRole('menu').getByText('Group', { exact: true }).click();
  await expect(page.locator('.react-flow__node-group').getByText('Group')).toBeVisible();

  await page.getByRole('button', { name: 'Save as...' }).click();
  const ask = page.getByRole('dialog');
  await expect(ask.getByRole('textbox')).toHaveValue('Untitled');   // a name, not a file name
  await ask.getByRole('textbox').fill('e2e/from-image');
  await ask.getByRole('button', { name: 'Save' }).click();
  await expect(page.getByText('Saved e2e/from-image', { exact: true })).toBeVisible();

  await page.getByRole('button', { name: 'Open', exact: true }).click();   // saved workflows as folders: e2e > from-image
  await page.getByRole('menu').getByText('e2e', { exact: true }).hover();
  await expect(page.getByRole('menu').getByText('from-image', { exact: true })).toBeVisible();
  await page.keyboard.press('Escape');
  await page.keyboard.press('Escape');
});

test('a job file opens laid out, a widget is edited, and it runs on the engine', async ({ page, request }) => {
  await page.getByRole('tab', { name: 'Canvas' }).click();
  await page.getByRole('button', { name: 'Open', exact: true }).click();
  const chooser = page.waitForEvent('filechooser');
  await page.getByRole('menu').getByText('From file...').click();
  await (await chooser).setFiles({ name: 'job.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(JOB)) });
  await expect(nodes(page)).toHaveCount(7);

  const sampler = nodes(page).filter({ hasText: 'KSampler' });
  const steps = sampler.getByRole('textbox', { name: 'steps' });
  await tap(steps);
  await steps.page().keyboard.type('6');
  await steps.page().keyboard.press('Enter');
  await expect(steps).toHaveValue('6');

  // the seed and what it does after a run are one field: a button beside it, its menu the four ways
  await expect(sampler.getByText('control', { exact: true })).toHaveCount(0);
  await sampler.getByRole('button', { name: /^Control:/ }).click();
  await page.getByRole('menu').getByText('increment').click();
  await expect(sampler.getByRole('button', { name: 'Control: increment' })).toBeVisible();

  // a node that saves: no filename prefix (ComfyShelf files what it makes); a collection and tags, both optional
  const saver = nodes(page).filter({ hasText: 'Save Image' });
  await expect(saver.getByText('filename_prefix')).toHaveCount(0);
  await expect(saver.getByLabel('collection')).toHaveValue('');
  await saver.getByLabel('collection').fill('canvas/made');
  await saver.getByLabel('tags').fill('night');
  await saver.getByLabel('tags').press('Enter');

  // the sampler and the decoder into a subgraph: entered, then out again
  await sampler.click({ position: { x: 40, y: 12 } });
  await nodes(page).filter({ hasText: 'VAE Decode' }).click({ position: { x: 40, y: 12 }, modifiers: ['Shift'] });
  await page.getByRole('button', { name: 'Edit', exact: true }).click();
  await page.getByRole('menu').getByText('Convert to subgraph').click();
  await expect(nodes(page)).toHaveCount(6);
  const sub = nodes(page).filter({ hasText: 'New Subgraph' });
  await sub.getByRole('button', { name: 'Open' }).click();
  await expect(page.locator('.react-flow__node-sgio')).toHaveCount(2);
  await expect(nodes(page)).toHaveCount(2);
  await page.getByRole('button', { name: 'Untitled', exact: true }).first().click();  // the crumb: the way back out
  await expect(nodes(page)).toHaveCount(6);

  await request.put('/api/queue/paused', { data: { paused: true } });   // the queue held: the run waits in it
  const started = page.waitForResponse(r => r.url().endsWith('/api/canvas/run') && r.status() === 200);
  await page.getByRole('button', { name: 'Run' }).click();
  const { prompt_id } = await (await started).json();
  await expect(page.getByRole('button', { name: 'Cancel run' })).toBeVisible();
  await expect(page.getByText('Waiting in the queue')).toBeVisible();
  await page.getByRole('button', { name: 'Cancel run' }).click();
  await expect(page.getByRole('button', { name: 'Cancel run' })).toBeHidden();
  await request.put('/api/queue/paused', { data: { paused: false } });
  const wf = await (await request.get(`/api/queue/${prompt_id}/workflow/job.json`)).json();  // the canvas went with the job
  expect(wf.definitions.subgraphs[0].nodes.find((n: { type: string }) => n.type === 'KSampler').widgets_values).toContain(6);
  expect(wf.definitions.subgraphs[0].nodes.find((n: { type: string }) => n.type === 'KSampler').widgets_values).toContain('increment');
  expect(wf.nodes.find((n: { type: string }) => n.type === 'SaveImage').properties.comfyshelf).toEqual({ collection: 'canvas/made', tags: ['night'] });
  await request.post('/api/queue/cancel', { data: { ids: [prompt_id] } });  // the stand-in's queue holds still: leave it as found
});

test('a workflow needing nodes the engine lacks says so, and installs their pack', async ({ page }) => {
  await page.getByRole('tab', { name: 'Canvas' }).click();
  await page.getByRole('button', { name: 'Open', exact: true }).click();
  const chooser = page.waitForEvent('filechooser');
  await page.getByRole('menu').getByText('From file...').click();
  const wf = { last_node_id: 1, last_link_id: 0, links: [], groups: [], version: 0.4, nodes: [
    { id: 1, type: 'SN_Thing', pos: [0, 0], size: [200, 60], flags: {}, order: 0, mode: 0, inputs: [], outputs: [{ name: 'FLOAT', type: 'FLOAT', links: [] }], properties: {} }] };
  await (await chooser).setFiles({ name: 'needs.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(wf)) });
  await expect(page.getByText('node type missing')).toBeVisible();
  await page.getByRole('button', { name: 'Install...' }).click();
  const dialog = page.getByRole('dialog', { name: 'Missing nodes' });
  await expect(dialog.getByRole('link', { name: 'Some Nodes' })).toBeVisible();
  await expect(dialog.getByRole('checkbox', { name: 'Some Nodes' })).toBeChecked();
  await dialog.getByRole('button', { name: 'Install 1' }).click();
  await page.getByRole('dialog', { name: 'Install 1 pack?' }).getByRole('button', { name: 'Install' }).click();
  await expect(page.getByText('node type missing')).toBeHidden({ timeout: 15_000 });  // built, the engine has it now
  await expect(nodes(page).getByText('Thing')).toBeVisible();
}
);

test('a missing model: one you have used instead, or one found and downloaded', async ({ page }) => {
  await page.getByRole('tab', { name: 'Canvas' }).click();
  await page.getByRole('button', { name: 'Open', exact: true }).click();
  const chooser = page.waitForEvent('filechooser');
  await page.getByRole('menu').getByText('From file...').click();
  const loader = (id: number, v: string) => ({ id, type: 'CheckpointLoaderSimple', pos: [id * 320, 0], size: [300, 100], flags: {}, order: 0, mode: 0, inputs: [],
    outputs: [{ name: 'MODEL', type: 'MODEL', links: [] }, { name: 'CLIP', type: 'CLIP', links: [] }, { name: 'VAE', type: 'VAE', links: [] }],
    properties: v === 'gone.safetensors' ? { models: [{ name: v, url: 'https://example.com/gone.safetensors', directory: 'checkpoints' }] } : {}, widgets_values: [v] });
  const wf = { last_node_id: 2, last_link_id: 0, links: [], groups: [], version: 0.4, nodes: [loader(1, 'gone.safetensors'), loader(2, 'other.safetensors')] };
  await (await chooser).setFiles({ name: 'models.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(wf)) });
  await expect(page.getByText('models missing')).toBeVisible();
  await page.getByRole('button', { name: 'Run' }).click();  // it cannot run yet: what it lacks is offered, nothing is queued
  const dialog = page.getByRole('dialog', { name: 'Missing models' });
  await expect(dialog).toBeVisible();
  await expect(page.getByText(/isn't in ComfyUI/)).toHaveCount(0);
  const gone = dialog.getByRole('row').filter({ hasText: 'gone.safetensors' });
  await expect(gone.getByRole('button', { name: 'Download' })).toBeVisible();  // the workflow's own link
  const middle = async (l: import('@playwright/test').Locator) => { const b = (await l.boundingBox())!; return b.y + b.height / 2; };
  await expect.poll(async () => Math.abs(await middle(gone.locator('input[aria-label="Instead of gone.safetensors"]')) - await middle(gone.getByRole('button', { name: 'Download' })))).toBeLessThan(15);  // one line: the list does not push the buttons under it (a second line is 30 px lower)
  await dialog.locator('input[aria-label="Instead of gone.safetensors"]').click();
  await page.getByRole('option', { name: 'sdxl_base', exact: true }).click();
  await expect(gone).toBeHidden();
  await dialog.getByRole('row').filter({ hasText: 'other.safetensors' }).getByRole('button', { name: 'Find...' }).click();
  await dialog.getByLabel('Search models').fill('ultrasharp');
  await dialog.getByRole('row').filter({ hasText: '4x UltraSharp' }).last().getByRole('button', { name: 'Use' }).click();  // its own row (in the search's table)
  await expect(dialog.getByText('4x-UltraSharp.pth')).toBeVisible();  // the workflow uses it now; downloading
});

test("ComfyUI's templates open on the canvas", async ({ page }) => {
  await page.getByRole('tab', { name: 'Canvas' }).click();
  await page.getByRole('button', { name: 'Open', exact: true }).click();
  await page.getByRole('menu').getByText('Templates...').click();
  await page.getByRole('dialog').getByText('Image generation').click();
  await page.getByRole('dialog').getByRole('button', { name: 'Open', exact: true }).click();  // from the template's page
  await expect(nodes(page)).toHaveCount(1);
  await expect(nodes(page).getByText('Empty Latent Image')).toBeVisible();
  await page.getByRole('button', { name: 'Export' }).click();  // kept as one of yours
  await page.getByRole('menu').getByText('Save as template...').click();
  await page.getByRole('dialog').getByLabel('Name').fill('My latent');
  await page.getByRole('dialog').getByRole('button', { name: 'Save' }).click();
  await page.getByRole('button', { name: 'Open', exact: true }).click();
  await page.getByRole('menu').getByText('Templates...').click();
  const yours = page.getByRole('dialog').locator('section').filter({ has: page.getByText('Yours', { exact: true }) });
  await expect(yours.getByText('My latent')).toBeVisible();
});

test("a template's page: what it is for, its stages and models, before it opens; Back returns to the list", async ({ page }) => {
  await page.getByRole('tab', { name: 'Canvas' }).click();
  await page.getByRole('button', { name: 'Open', exact: true }).click();
  await page.getByRole('menu').getByText('Templates...').click();
  const dialog = page.getByRole('dialog');
  await dialog.getByPlaceholder('Search templates').fill('hires');
  await dialog.getByText('Generate, hires pass, upscale (SDXL)').click();
  const about = dialog.getByRole('region', { name: 'Template' });
  await expect(about.getByText('A large, detailed SDXL picture in one run.')).toBeVisible();  // its purpose
  await expect(about.getByRole('listitem')).toHaveText(['Models', 'Prompt', 'Generate', 'Hires pass', 'Upscale', 'Save'].map(x => new RegExp(x)));
  await expect(about.getByRole('row').filter({ hasText: '4x-UltraSharp.safetensors' })).toContainText('Here');  // the engine has it
  const base = about.getByRole('row').filter({ hasText: 'sd_xl_base_1.0.safetensors' });
  await expect(base).toContainText('Missing');
  await expect(base.getByRole('link', { name: 'Link' })).toHaveAttribute('href', /huggingface\.co/);
  await expect(about.getByText('about 10 GB')).toBeVisible();
  await page.goBack();  // the browser's Back: the list as it was, the search kept
  await expect(dialog.getByPlaceholder('Search templates')).toHaveValue('hires');
  await expect(about).toHaveCount(0);
  await expect(dialog.getByText('A large, detailed SDXL picture in one run.')).toBeVisible();  // the card's line now
  await dialog.getByText('Generate, hires pass, upscale (SDXL)').click();
  await dialog.getByRole('button', { name: 'Open', exact: true }).click();
  const missing = page.getByRole('dialog').filter({ has: page.getByText('Missing models', { exact: true }) });  // what the page said is missing, offered at once
  await expect(missing.getByText('sd_xl_base_1.0.safetensors')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(dialog).toHaveCount(0);
  const box = nodes(page).filter({ hasText: 'Generate, hires pass, upscale (SDXL)' });  // one box: the settings people change
  await expect(nodes(page)).toHaveCount(3);  // and what it saves and keeps, outside
  for (const name of ['Prompt', 'Negative prompt', 'width', 'height', 'seed', 'denoise']) await expect(box.getByText(name, { exact: true })).toBeVisible();
  await box.getByRole('button', { name: 'Open' }).click();  // every node inside, by stage
  await expect(nodes(page).filter({ hasText: 'Upscale Image By' }).first()).toBeVisible();
  await expect(page.getByText('Hires pass', { exact: true })).toBeVisible();
});

test('each workflow opens in its own tab; closing one with changes asks', async ({ page }) => {
  await page.getByRole('tab', { name: /Canvas/ }).click();
  const tabs = page.getByRole('tablist', { name: 'Open workflows' }).getByRole('tab');
  await expect(tabs).toHaveCount(1);
  await page.getByRole('button', { name: 'New workflow' }).click();  // the empty untouched tab is reused: still one
  await expect(tabs).toHaveCount(1);
  await page.getByRole('tab', { name: /Gallery/ }).click();
  await page.locator('[data-i]').first().click({ button: 'right' });
  await openInCanvas(page);
  await expect(tabs).toHaveCount(1);  // the empty tab took it
  await page.getByRole('button', { name: 'New workflow' }).click();
  await expect(tabs).toHaveCount(2);
  await expect(tabs.nth(1)).toHaveAttribute('aria-selected', 'true');
  await tabs.nth(0).click();  // back to the image's: its nodes are there
  await expect(page.locator('.react-flow__node').first()).toBeVisible();
  await page.getByRole('button', { name: 'Add node' }).click();
  await page.getByRole('dialog').getByPlaceholder('Search nodes').fill('preview image');
  await page.keyboard.press('Enter');
  await page.getByRole('button', { name: /^Close Untitled/ }).first().click();
  const sure = page.getByRole('dialog', { name: 'Save changes?' });   // as ComfyUI: save, close anyway, or keep it
  await expect(sure.getByRole('button', { name: 'Close without saving' })).toBeVisible();
  await sure.getByRole('button', { name: 'Cancel' }).click();
  await expect(tabs).toHaveCount(2);
  await page.getByRole('button', { name: /^Close Untitled/ }).first().click();
  await sure.getByRole('button', { name: 'Save', exact: true }).click();   // Save: named first, then closed
  await expect(page.getByRole('dialog').getByRole('textbox')).toHaveValue('Untitled');
  await page.getByRole('dialog').getByRole('textbox').fill('e2e/closed-saved');
  await page.getByRole('dialog').getByRole('button', { name: 'Save', exact: true }).click();
  await expect(tabs).toHaveCount(1);
  await page.getByRole('button', { name: 'Open', exact: true }).click();
  await page.getByRole('menu').getByText('e2e', { exact: true }).hover();
  await expect(page.getByRole('menu').getByText('closed-saved', { exact: true })).toBeVisible();
  await page.keyboard.press('Escape'); await page.keyboard.press('Escape');
  await page.getByRole('button', { name: /^Close Untitled/ }).last().click();  // the empty one: gone without a word
  await expect(tabs).toHaveCount(1);
});

test('in a text field of a node, Shift+click selects text up to there (it is not the canvas\'s)', async ({ page }) => {
  await page.locator('[data-i]').first().click({ button: 'right' });
  await openInCanvas(page);
  const node = page.locator('.react-flow__node').filter({ hasText: 'Concatenate' }).first();
  const area = node.locator('textarea').first();
  await area.click({ position: { x: 10, y: 8 } });
  await expect(area).toBeFocused();  // the click taken (its node selected, the field focused) before the next lands
  const box = await settledBox(area);
  await page.keyboard.down('Shift');
  await page.mouse.click(box.x + box.width - 20, box.y + 8);
  await page.keyboard.up('Shift');
  const sel = await area.evaluate((el: HTMLTextAreaElement) => [el.selectionStart, el.selectionEnd, document.activeElement === el]);
  expect(sel[2]).toBe(true);
  expect((sel[1] as number) - (sel[0] as number)).toBeGreaterThan(3);
  await expect(node).toHaveClass(/selected/);  // and its node stays selected
});

test('a number on a node, as ComfyUI\'s: drag it, − and +, click to type (a sum is worked out), what is typed stays as typed', async ({ page }) => {
  await page.locator('[data-i]').first().click({ button: 'right' });
  await openInCanvas(page);
  const lora = nodes(page).filter({ hasText: 'Load LoRA' }).first();
  const field = lora.getByRole('textbox', { name: 'strength_model' });
  await expect(field).toHaveValue('1');
  await lora.getByRole('button', { name: 'More strength_model' }).click();
  await expect(field).toHaveValue('1.01');
  await lora.getByRole('button', { name: 'Less strength_model' }).click();
  await expect(field).toHaveValue('1');
  const fb = (await field.boundingBox())!;   // dragged right: a step per 10 pixels
  await page.mouse.move(fb.x + 10, fb.y + fb.height / 2); await page.mouse.down();
  await page.mouse.move(fb.x + 25, fb.y + fb.height / 2, { steps: 3 }); await page.mouse.move(fb.x + 41, fb.y + fb.height / 2, { steps: 3 }); await page.mouse.up();
  await expect(field).toHaveValue('1.03');
  await tap(field);                           // a click: typing, the number selected
  await expect(field).toBeFocused();
  expect(await field.evaluate((el: HTMLInputElement) => el.selectionEnd! - el.selectionStart!)).toBe(4);
  await page.keyboard.type('0.2');
  await expect(field).toHaveValue('0.2');
  await page.keyboard.press('Backspace');
  await expect(field).toHaveValue('0.');      // as typed: not "0"
  await page.keyboard.type('3');
  await expect(field).toHaveValue('0.3');
  await page.keyboard.press('Enter');
  await expect(field).toHaveValue('0.3');
  await tap(field);
  await page.keyboard.type('1/4+0.5');         // a sum
  await page.keyboard.press('Enter');
  await expect(field).toHaveValue('0.75');
  await tap(field);
  await page.keyboard.press('ArrowUp');
  await expect(field).toHaveValue('0.76');
  await page.keyboard.type('abc');            // not a number: the last one is back
  await page.keyboard.press('Tab');
  await expect(field).toHaveValue('0.76');
  const steps = nodes(page).filter({ hasText: 'KSampler' }).first().getByRole('textbox', { name: 'steps' });
  await tap(steps);
  await page.keyboard.type('0');              // below the input's range: put within it
  await page.keyboard.press('Enter');
  await expect(steps).toHaveValue('1');
  const seed = nodes(page).filter({ hasText: 'KSampler' }).first().getByRole('textbox', { name: 'seed' });
  await tap(seed);
  await page.keyboard.type('12345678901234');
  await page.keyboard.press('Enter');
  await expect(seed).toHaveValue('12345678901234');
});

test('a node resizes from any side or corner, selected or not', async ({ page }) => {
  await page.locator('[data-i]').first().click({ button: 'right' });
  await openInCanvas(page);
    let node = nodes(page).filter({ hasText: 'Save Image' }).first();  // the last one: room to its right and below
  await expect(node).not.toHaveClass(/selected/);
  const drag = async (from: (b: { x: number; y: number; width: number; height: number }) => [number, number], dx: number, dy: number) => {
    const b = await settledBox(node), [x, y] = from(b);  // the canvas fits itself into view as it opens
    await reaches(node, x, y);
    // at a person's pace: moves in steps, as a hand makes them, each after the page has taken the one before
    await page.mouse.move(x, y); await page.mouse.down(); await page.mouse.move(x + dx, y + dy, { steps: 6 }); await page.mouse.up();
    return [b, (await node.boundingBox())!] as const;
  };
  let [was, now] = await drag(b => [b.x + b.width - 1, b.y + b.height - 1], 40, 40);   // a corner: both ways
  expect(now.width).toBeGreaterThan(was.width + 20);
  expect(now.height).toBeGreaterThan(was.height + 20);
  [was, now] = await drag(b => [b.x + b.width, b.y + b.height * 0.8], 40, 0);          // the right side, low down
  expect(now.width).toBeGreaterThan(was.width + 20);
  expect(Math.abs(now.height - was.height)).toBeLessThan(2);
  [was, now] = await drag(b => [b.x + b.width / 2, b.y + b.height], 0, 30);            // the bottom: taller
  expect(now.height).toBeGreaterThan(was.height + 15);
  node = nodes(page).filter({ hasText: 'Empty Latent Image' }).first();                // one with room to its left and above
  [was, now] = await drag(b => [b.x + 1, b.y + 1], -16, -16);                          // the opposite corner: its far corner in place
  expect(now.width).toBeGreaterThan(was.width + 8);
  expect(now.height).toBeGreaterThan(was.height + 8);
  expect(Math.abs(now.x + now.width - was.x - was.width)).toBeLessThan(3);
  [was, now] = await drag(b => [b.x, b.y + b.height * 0.8], -16, 0);                   // the left side
  expect(now.width).toBeGreaterThan(was.width + 8);
  [was, now] = await drag(b => [b.x + b.width / 2, b.y], 0, -16);                      // the top
  expect(now.height).toBeGreaterThan(was.height + 8);
  [was, now] = await drag(b => [b.x + b.width, b.y + b.height / 2], -30, 0);           // and smaller again
  expect(now.width).toBeLessThan(was.width - 15);
});

test('Ctrl and a drag over the canvas selects the nodes the box touches', async ({ page }) => {
  await page.locator('[data-i]').first().click({ button: 'right' });
  await openInCanvas(page);
  const a = (await nodes(page).filter({ hasText: 'VAE Decode' }).first().boundingBox())!, b = (await nodes(page).filter({ hasText: 'Save Image' }).first().boundingBox())!;
  await expect(page.locator('.react-flow__node.selected')).toHaveCount(0);
  for (const key of ['Control', 'Shift'] as const) {
    await page.keyboard.down(key);
    await page.mouse.move(a.x + a.width / 2, a.y + a.height + 60);   // from empty canvas below the first...
    await page.mouse.down();
    await page.mouse.move(b.x, b.y + b.height / 2, { steps: 4 });
    await page.mouse.move(b.x + b.width / 2, b.y + b.height / 2, { steps: 4 });   // ...up into both
    await page.mouse.up();
    await page.keyboard.up(key);
    await expect(nodes(page).filter({ hasText: 'Save Image' }).first()).toHaveClass(/selected/);
    await expect(nodes(page).filter({ hasText: 'VAE Decode' }).first()).toHaveClass(/selected/);
    await page.mouse.click(a.x + a.width / 2, a.y + a.height + 120);   // empty canvas: nothing selected
    await expect(page.locator('.react-flow__node.selected')).toHaveCount(0);
  }
});

test("ComfyUI's canvas keys and gestures: collapse, pin, Alt+drag copies, a prompt's weights", async ({ page }) => {
  await page.locator('[data-i]').first().click({ button: 'right' });
  await openInCanvas(page);
  const saveId = await nodes(page).filter({ hasText: 'Save Image' }).first().getAttribute('data-id');
  const save = page.locator(`.react-flow__node[data-id="${saveId}"]`);   // the node itself, whatever its title
  await expect(save).toBeVisible();
  const count = await nodes(page).count();

  // collapse: its title only, its link still there; from its menu, and Alt+C
  const tall = (await save.boundingBox())!.height;
  await save.getByRole('button', { name: 'Node menu' }).click();
  await page.getByRole('menu').getByText('Collapse', { exact: true }).click();
  await expect.poll(async () => (await save.boundingBox())!.height).toBeLessThan(tall / 2);
  await expect(save.getByLabel('collection')).toBeHidden();
  // every link meets the collapsed node at its title's ends, on the node itself
  const box = (await save.boundingBox())!;
  for (const h of await save.locator('.react-flow__handle').all()) {
    const hb = (await h.boundingBox())!;
    expect(hb.y + hb.height / 2).toBeGreaterThan(box.y); expect(hb.y + hb.height / 2).toBeLessThan(box.y + box.height);
    expect(Math.min(Math.abs(hb.x + hb.width / 2 - box.x), Math.abs(hb.x + hb.width / 2 - box.x - box.width))).toBeLessThan(8);
  }
  await save.getByRole('button', { name: 'Expand' }).click();   // the dot in its title, as in ComfyUI
  await expect(save.getByLabel('collection')).toBeVisible();
  await save.getByRole('button', { name: 'Collapse' }).click();
  await expect(save.getByLabel('collection')).toBeHidden();
  const beside = save.locator('header [class*="spring"]');
  await beside.dblclick();   // a double click on its bar, beside the title: expanded
  await expect(save.getByLabel('collection')).toBeVisible();
  await save.locator('[data-title]').dblclick();                       // on the title's text: renamed there
  await page.keyboard.type('Keeper');
  await page.keyboard.press('Enter');
  await expect(save.locator('[data-title]')).toHaveText('Keeper');
  await expect(save.getByLabel('collection')).toBeVisible();          // and not collapsed by it
  await beside.dblclick();
  await expect(save.getByLabel('collection')).toBeHidden();
  const edges = await page.locator('.react-flow__edge').count();
  await save.click({ position: { x: 30, y: 10 } });
  await page.keyboard.press('Alt+c');
  await expect.poll(async () => (await save.boundingBox())!.height).toBeGreaterThan(tall - 2);
  expect(await page.locator('.react-flow__edge').count()).toBe(edges);

  // pin: it stays where it is
  await page.keyboard.press('p');
  await expect(save.getByText('pinned')).toBeVisible();
  let b = (await save.boundingBox())!;
  await page.mouse.move(b.x + 30, b.y + 10); await page.mouse.down(); await page.mouse.move(b.x + 60, b.y + 60, { steps: 4 }); await page.mouse.up();
  expect(Math.abs((await save.boundingBox())!.x - b.x)).toBeLessThan(2);
  await save.click({ position: { x: 30, y: 10 } });
  await page.keyboard.press('p');
  await expect(save.getByText('pinned')).toHaveCount(0);

  // Alt and a drag: a copy where it is dropped, the node where it was
  b = (await save.boundingBox())!;
  await page.keyboard.down('Alt');
  await page.mouse.move(b.x + 30, b.y + 10); await page.mouse.down(); await page.mouse.move(b.x + 40, b.y + 60, { steps: 4 }); await page.mouse.move(b.x + 30, b.y + b.height + 60, { steps: 4 }); await page.mouse.up();
  await page.keyboard.up('Alt');
  await expect(nodes(page)).toHaveCount(count + 1);
  await expect(nodes(page).filter({ hasText: 'Keeper' })).toHaveCount(2);
  expect(Math.abs((await save.boundingBox())!.y - b.y)).toBeLessThan(2);

  // Ctrl+Up on a prompt's selected words: they weigh more
  const area = nodes(page).filter({ hasText: 'Concatenate' }).first().locator('textarea').first();
  await area.click();
  await page.keyboard.press('ControlOrMeta+a');
  await page.keyboard.type('a red car');
  await page.keyboard.press('Shift+ArrowLeft'); await page.keyboard.press('Shift+ArrowLeft'); await page.keyboard.press('Shift+ArrowLeft');
  await page.keyboard.press('Control+ArrowUp');
  await page.keyboard.press('Control+ArrowUp');
  await expect(area).toHaveValue('a red (car:1.1)');
  await page.keyboard.press('Control+ArrowDown');
  await page.keyboard.press('Control+ArrowDown');
  await expect(area).toHaveValue('a red car');
});

test("a group is held by its title: its body is the canvas's", async ({ page }) => {
  await page.getByRole('tab', { name: 'Canvas' }).click();
  await page.getByRole('button', { name: 'Open', exact: true }).click();
  const chooser = page.waitForEvent('filechooser');
  await page.getByRole('menu').getByText('From file...').click();
  await (await chooser).setFiles({ name: 'two.json', mimeType: 'application/json', buffer: readFileSync('../templates/Basics/two_passes.json') });
  const group = page.locator('.react-flow__node-group').filter({ hasText: 'First pass' }).first(), size = nodes(page).filter({ hasText: 'Size' }).first();
  await expect(size).toBeVisible();
  const g = (await group.boundingBox())!, at = (await size.boundingBox())!;
  const spot: [number, number] = [g.x + 40, g.y + g.height - 30];   // inside the group, under its Size node, on no node
  await page.mouse.click(...spot);
  await expect(group).not.toHaveClass(/selected/);
  await page.mouse.move(...spot); await page.mouse.down(); await page.mouse.move(spot[0] + 40, spot[1] - 30, { steps: 4 }); await page.mouse.up();
  const moved = (await size.boundingBox())!, g2 = (await group.boundingBox())!;
  expect(moved.x - at.x).toBeGreaterThan(30);                       // the canvas moved: the group and its nodes alike
  expect(Math.abs((g2.x - g.x) - (moved.x - at.x))).toBeLessThan(2);
  await page.mouse.click(g2.x + g2.width - 90, g2.y + 6);            // its title selects it (clear of the notice over the canvas)...
  await expect(group).toHaveClass(/selected/);
  const t = (await group.boundingBox())!;
  await page.mouse.move(t.x + t.width - 90, t.y + 6); await page.mouse.down(); await page.mouse.move(t.x + t.width - 70, t.y + 30, { steps: 4 }); await page.mouse.up();
  const g3 = (await group.boundingBox())!, size3 = (await size.boundingBox())!;
  expect(g3.x - t.x).toBeGreaterThan(10);                           // ...and moves it, its nodes with it
  expect(Math.abs((size3.x - moved.x) - (g3.x - t.x))).toBeLessThan(3);
});

test('a run shows the node at work and the sampler\'s preview, for every run of a batch', async ({ page, request }) => {
  await page.getByRole('tab', { name: 'Canvas' }).click();
  await page.getByRole('button', { name: 'Open', exact: true }).click();
  const chooser = page.waitForEvent('filechooser');
  await page.getByRole('menu').getByText('From file...').click();
  await (await chooser).setFiles({ name: 'job.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(JOB)) });
  await expect(nodes(page)).toHaveCount(7);
  await request.post('/api/queue/cancel', { data: { ids: (await (await request.get('/api/queue')).json()).pending.map((j: { id: string }) => j.id) } });
  const total = async () => (await (await request.get('/api/images?limit=1')).json()).total as number, before = await total();
  await request.post('/api/test/engine?paused=false&seconds=3');   // the stand-in engine runs what it is given, slowly enough to watch
  try {
    await page.getByRole('textbox', { name: 'Runs' }).fill('2');
    const sampler = nodes(page).filter({ hasText: 'KSampler' }).first().locator('> div').first();
    const runs: string[] = [];
    page.on('response', async r => { if (r.url().endsWith('/api/canvas/run') && r.status() === 200) runs.push((await r.json()).prompt_id); });
    await page.getByRole('button', { name: 'Run' }).click();
    for (const n of [0, 1]) {   // the first run, then the second: the sampler lit, its preview on it
      await expect(sampler).toHaveClass(/running/, { timeout: 15_000 });
      await expect(sampler.getByAltText('Preview')).toBeVisible();
      await expect.poll(() => runs.length).toBe(2);
      await expect.poll(async () => (await (await request.get(`/api/canvas/run/${runs[n]}`)).json()).finished, { timeout: 20_000 }).toBe(true);
    }
    await expect(sampler).not.toHaveClass(/running/);
    await expect(nodes(page).filter({ hasText: 'Save Image' }).first().locator('img')).toBeVisible();   // and what it made
  } finally {
    await request.post('/api/test/engine?paused=true');
    // the library as the other tests expect it: what these runs made, gone (once it has all arrived)
    await expect.poll(async () => { await request.post('/api/test/unmake'); return total(); }, { timeout: 15_000 }).toBe(before);
  }
});

test('a job opened from its forming card (its menu, or dropped on the canvas) shows the node at work and the sampler\'s preview', async ({ page, request }) => {
  test.setTimeout(90_000);  // a whole job run, its own waits up to a minute together
  await request.post('/api/queue/cancel', { data: { ids: (await (await request.get('/api/queue')).json()).pending.map((j: { id: string }) => j.id) } });
  const total = async () => (await (await request.get('/api/images?limit=1')).json()).total as number, before = await total();
  const items = (await (await request.get('/api/images', { params: { limit: 1, meta: 'with' } })).json()).items;
  const made = await (await request.post('/api/gen/submit', { data: { image_id: items[0].id, seed_mode: 'list', seed_spec: '987002' } })).json();
  const pid = made.prompt_ids[0] as string;
  await request.post('/api/test/engine?paused=false&seconds=8');
  // previews answered slower than the steps come (a slow machine, the page over a network) still show: each answer
  // held until the next step has asked for its own
  let held: Route | null = null;
  await page.route('**/api/comfy/preview?*', async r => { const was = held; held = r; await was?.continue(); });
  try {
    await page.goto('/#tab=gallery');
    const card = page.locator(`[data-i][data-making="${pid}"]`);
    await expect(card.getByText('In progress')).toBeVisible({ timeout: 15_000 });
    await card.click({ button: 'right' });
    await page.getByRole('menu').getByText('Open in canvas').click();  // watched at once: the job is running
    const sampler = nodes(page).filter({ hasText: 'KSampler' }).first().locator('> div').first();
    await expect(sampler).toHaveClass(/running/, { timeout: 15_000 });
    await expect(sampler.getByAltText('Preview')).toBeVisible({ timeout: 10_000 });
    const done = await sampler.locator('[class*="progress"] > div').evaluate(d => parseFloat((d as HTMLElement).style.width));
    expect(done).toBeLessThan(100);  // shown while sampling, not only once the last step's answer is the last one asked
    await expect(sampler).not.toHaveClass(/running/, { timeout: 20_000 });
    await expect(nodes(page).filter({ hasText: 'Save Image' }).first().locator('img')).toBeVisible();
    // the same card dropped on the canvas opens the job too, with what it made
    const tabs = page.getByRole('tablist', { name: 'Open workflows' }).getByRole('tab'), open = await tabs.count();
    await page.locator('.react-flow__pane').first().evaluate((el, id) => { const t = new DataTransfer(); t.setData('application/x-comfyshelf-job', id); t.setData('text/uri-list', '/api/file/1/x.png');
      el.dispatchEvent(new DragEvent('drop', { bubbles: true, cancelable: true, dataTransfer: t })); }, pid);
    await expect(tabs).toHaveCount(open + 1);
    await expect(nodes(page).filter({ hasText: 'Save Image' }).first().locator('img')).toBeVisible();
  } finally {
    await request.post('/api/test/engine?paused=true');
    await expect.poll(async () => { await request.post('/api/test/unmake'); return total(); }, { timeout: 15_000 }).toBe(before);
  }
});

test('Enhance > Inpaint opens the image on the canvas, ready for a mask, with its prompt and model', async ({ page }) => {
  const card = page.locator('[data-gallery] [data-i]:not([data-making])').first();
  await card.click({ button: 'right' });
  await page.getByRole('menu').getByText('Enhance', { exact: true }).hover();
  await page.getByRole('menuitem', { name: 'Inpaint...' }).click();
  // the server uploads the picture to the engine and builds the workflow first
  await expect(page.getByRole('tab', { name: 'Canvas' })).toHaveAttribute('aria-selected', 'true', { timeout: 15_000 });
  const load = nodes(page).filter({ hasText: 'Image to inpaint' });
  await expect(load).toHaveCount(1);
  await expect(load.locator('img').first()).toBeVisible();   // the image itself, uploaded to the engine
  for (const t of ['Set Latent Noise Mask', 'KSampler', 'Image Composite Masked', 'Save Image'])
    await expect(nodes(page).filter({ hasText: t }).first()).toBeVisible();
  await expect(nodes(page).filter({ hasText: 'Empty Latent Image' })).toHaveCount(0);
});

test('a workflow is usable with its own node types alone: the list of every node arrives behind', async ({ page }) => {
  let release = () => {};
  const held = new Promise<void>(f => { release = f; });
  await page.route(/\/api\/canvas\/nodes(\?|$)/, async r => { await held; await r.fallback(); });  // the whole list: megabytes, held back
  await page.locator('[data-i]').first().click({ button: 'right' });
  await page.getByRole('menu').getByText('Open in canvas').click();
  const node = nodes(page).filter({ hasText: 'Concatenate' }).first();
  const area = node.locator('textarea').first();
  await expect(area).toBeEnabled({ timeout: 20_000 });  // its real fields, from the workflow's own node types
  await expect(node.locator('fieldset[disabled]')).toHaveCount(0);
  await area.click();
  await page.keyboard.press('ControlOrMeta+End');
  const before = await area.inputValue();
  await page.keyboard.type(' at dusk');
  await expect(area).toHaveValue(before + ' at dusk');
  release();  // the whole list comes in: what was typed stays, and every node can be added
  await expect(area).toHaveValue(before + ' at dusk');
  await page.locator('.react-flow__pane').dblclick({ position: { x: 30, y: 300 } });
  const search = page.getByRole('dialog', { name: 'Add a node' });
  await search.getByPlaceholder('Search nodes').fill('ksampler');
  await expect(search.getByRole('option').first()).toBeVisible();
});

test('while the engine\'s node types arrive, a node\'s fields take no typing: nothing typed is lost when the real ones come', async ({ page }) => {
  let release = () => {};
  const held = new Promise<void>(f => { release = f; });
  await page.route(/\/api\/canvas\/nodes/, async r => { await held; await r.fallback(); });
  await page.locator('[data-i]').first().click({ button: 'right' });
  await page.getByRole('menu').getByText('Open in canvas').click();
  const node = nodes(page).filter({ hasText: 'Concatenate' }).first();
  await expect(node.locator('fieldset[disabled]')).toHaveCount(1, { timeout: 20_000 });  // drawn, its fields on hold
  await expect(node.locator('textarea').first()).toBeDisabled();
  release();
  const area = node.locator('textarea').first();
  await expect(area).toBeEnabled();  // the node's real fields
  await area.click();
  await page.keyboard.press('ControlOrMeta+End');
  const before = await area.inputValue();
  await page.keyboard.type(' at dusk');
  await expect(area).toHaveValue(before + ' at dusk');
});

test('Ctrl+Z in a field of a node undoes the typing, as in any field; on the canvas it undoes the last change', async ({ page }) => {
  await page.locator('[data-i]').first().click({ button: 'right' });
  await openInCanvas(page);
  const area = nodes(page).filter({ hasText: 'Concatenate' }).first().locator('textarea').first();
  await area.click();
  await page.keyboard.press('ControlOrMeta+End');
  const before = await area.inputValue();
  await page.keyboard.type(' at dusk');
  await expect(area).toHaveValue(before + ' at dusk');
  await page.keyboard.press('ControlOrMeta+z');
  await expect(area).toHaveValue(before);
  await page.keyboard.press('ControlOrMeta+Shift+z');
  await expect(area).toHaveValue(before + ' at dusk');
  await page.keyboard.press('ControlOrMeta+z');
  await expect(area).toHaveValue(before);
  const steps = nodes(page).filter({ hasText: 'KSampler' }).first().getByRole('textbox', { name: 'steps' });
  const was = await steps.inputValue();
  await tap(steps); await page.keyboard.type('9');
  await page.keyboard.press('ControlOrMeta+z');
  await expect(steps).toHaveValue(was);
  await page.keyboard.press('ControlOrMeta+a'); await page.keyboard.type('9');
  await page.locator('.react-flow__pane').click({ position: { x: 5, y: 5 } });   // out of the field: the canvas's undo
  await page.keyboard.press('ControlOrMeta+z');
  await expect(steps).toHaveValue(was);
});

test("a widget's socket shows on hover, while a link is drawn, or when linked, as in ComfyUI", async ({ page }) => {
  await page.locator('[data-i]').first().click({ button: 'right' });
  await openInCanvas(page);
  const ks = nodes(page).filter({ hasText: 'KSampler' }).first(), row = ks.locator('[class*="widget"]').filter({ has: page.getByRole('textbox', { name: 'steps' }) });
  const dot = row.locator('.react-flow__handle');
  await page.mouse.move(5, 300);
  await expect.poll(() => dot.evaluate(e => getComputedStyle(e).opacity)).toBe('0');
  await row.hover();
  await expect.poll(() => dot.evaluate(e => getComputedStyle(e).opacity)).toBe('1');
});

test("a tab's menu, as ComfyUI's: rename, duplicate, close the others", async ({ page }) => {
  await page.locator('[data-i]').first().click({ button: 'right' });
  await openInCanvas(page);
  await page.getByRole('button', { name: 'Save as...' }).click();
  await expect(page.getByRole('dialog').getByRole('textbox')).toHaveValue('Untitled');
  await page.getByRole('dialog').getByRole('textbox').fill('e2e/tabbed');
  await page.getByRole('dialog').getByRole('button', { name: 'Save' }).click();
  const tabs = page.getByRole('tablist', { name: 'Open workflows' }).getByRole('tab');
  await tabs.filter({ hasText: 'e2e/tabbed' }).click({ button: 'right' });
  await page.getByRole('menu').getByText('Rename...').click();
  await expect(page.getByRole('dialog').getByRole('textbox')).toHaveValue('e2e/tabbed');
  await page.getByRole('dialog').getByRole('textbox').fill('e2e/renamed');
  await page.getByRole('dialog').getByRole('button', { name: 'Rename' }).click();
  await expect(tabs.filter({ hasText: 'e2e/renamed' })).toBeVisible();
  await tabs.filter({ hasText: 'e2e/renamed' }).click({ button: 'right' });
  await page.getByRole('menu').getByText('Duplicate', { exact: true }).click();
  await expect(tabs).toHaveCount(2);
  await tabs.first().click({ button: 'right' });
  await page.getByRole('menu').getByText('Close other tabs').click();
  await expect(tabs).toHaveCount(1);
  await expect(tabs.first()).toContainText('e2e/renamed');
});

test('a right click, as in ComfyUI: a node\'s menu, the canvas\'s menu (add a node by category, a group), a group\'s menu', async ({ page }) => {
  await page.locator('[data-i]').first().click({ button: 'right' });
  await openInCanvas(page);
  const ks = nodes(page).filter({ hasText: 'KSampler' }).first();
  await ks.locator('header').click({ button: 'right' });
  const menu = page.getByRole('menu');
  for (const e of ['Rename...', 'Copy', 'Duplicate', 'Pin', 'Bypass', 'Mute', 'Convert to subgraph', 'Collapse', 'Color', 'Delete']) await expect(menu.getByText(e, { exact: true })).toBeVisible();
  await menu.getByText('Bypass', { exact: true }).click();
  await expect(ks.getByText('bypass')).toBeVisible();
  const count = await nodes(page).count();
  const pane = (await page.locator('.react-flow__pane').boundingBox())!;
  await page.mouse.click(pane.x + 600, pane.y + pane.height - 80, { button: 'right' });   // empty canvas
  await menu.getByText('Add node', { exact: true }).hover();
  await menu.getByText('latent', { exact: true }).hover();   // a category, then a node in it
  await expect(page.getByRole('menu')).toHaveCount(3);   // the category's own list, open
  await page.getByRole('menu').last().getByRole('menuitem').first().click();
  await expect(nodes(page)).toHaveCount(count + 1);
  await page.mouse.click(pane.x + 1000, pane.y + pane.height - 80, { button: 'right' });   // beside the new node
  await menu.getByText('Add group', { exact: true }).click();
  const group = page.locator('.react-flow__node-group').last();
  await expect(group).toBeVisible();
  await group.locator('[class*="groupTitle"]').click({ button: 'right' });
  await expect(menu.getByText('Fit to nodes', { exact: true })).toBeVisible();
  await menu.getByText('Remove group', { exact: true }).click();
  await expect(page.locator('.react-flow__node-group')).toHaveCount(0);
});

test('links as in ComfyUI: the dot in the middle, letting go on a node or on empty canvas, a deleted node bridged', async ({ page }) => {
  await page.locator('[data-i]').first().click({ button: 'right' });
  await openInCanvas(page);
  const edges = page.locator('.react-flow__edge'), menu = page.getByRole('menu');
  await expect(nodes(page).filter({ hasText: 'Load LoRA' }).first()).toBeVisible();
  const e0 = await edges.count(), n0 = await nodes(page).count();

  // a node deleted in a chain: what went in comes out past it (MODEL in, MODEL out)
  await nodes(page).filter({ hasText: 'Load LoRA' }).first().locator('header').click({ button: 'right' });
  await menu.getByText('Delete', { exact: true }).click();
  await expect(nodes(page)).toHaveCount(n0 - 1);
  await expect(edges).toHaveCount(e0 - 1);

  // the dot on the link into VAE Decode's vae: deleting it
  const decode = nodes(page).filter({ hasText: 'VAE Decode' }).first();
  const vaeIn = decode.locator('.react-flow__handle[data-handleid="in:vae"]');
  const linkIn = page.locator(`.react-flow__edge[aria-label*="${await decode.getAttribute('data-id')}"]`);
  const dots = page.getByRole('button', { name: 'Link menu' });
  const vb = (await vaeIn.boundingBox())!;
  let best = -1, dist = 1e9;
  for (let i = 0; i < await dots.count(); i++) { const b = (await dots.nth(i).boundingBox())!; const d = Math.hypot(b.x - vb.x, b.y - vb.y); if (b.x < vb.x && d < dist) { dist = d; best = i; } }
  void linkIn;
  await dots.nth(best).click();
  await menu.getByText('Add reroute', { exact: true }).click();   // a reroute on it: one more node, one more link
  await expect(nodes(page).or(page.locator('.react-flow__node-reroute'))).toHaveCount(n0);
  await expect(edges).toHaveCount(e0);

  // a link let go on empty canvas: a menu (Search, nodes that take it, a reroute)
  const latent = nodes(page).filter({ hasText: 'Empty Latent Image' }).first(), out = latent.locator('.react-flow__handle[data-handleid="out:0"]');
  const ob = (await out.boundingBox())!, pane = (await page.locator('.react-flow__pane').boundingBox())!;
  const drag = async (x: number, y: number) => {
    await page.mouse.move(ob.x + ob.width / 2, ob.y + ob.height / 2); await page.mouse.down();
    await page.mouse.move((ob.x + x) / 2, (ob.y + y) / 2, { steps: 4 }); await page.mouse.move(x, y, { steps: 4 }); await page.mouse.up();
  };
  await drag(ob.x + 60, pane.y + pane.height - 60);
  await expect(menu.getByText('Search...', { exact: true })).toBeVisible();
  await menu.getByText('Add reroute', { exact: true }).click();
  await expect(edges).toHaveCount(e0 + 1);

  // let go on a node's body: its first fitting input (VAE Decode's samples)
  const db = (await decode.boundingBox())!;
  await drag(db.x + db.width / 2, db.y + db.height / 2);
  await expect(page.locator(`.react-flow__edge[aria-label="Edge from ${await latent.getAttribute('data-id')} to ${await decode.getAttribute('data-id')}"]`)).toHaveCount(1);
  await expect(edges).toHaveCount(e0 + 1);   // it took the place of the link that was there

  // from an input let go on empty canvas: nodes that give it; the one picked feeds the input
  const vb2 = (await vaeIn.boundingBox())!, reroutes = page.locator('.react-flow__node-reroute');
  await page.mouse.move(vb2.x + vb2.width / 2, vb2.y + vb2.height / 2); await page.mouse.down();
  await page.mouse.move(vb2.x - 80, pane.y + pane.height - 80, { steps: 4 }); await page.mouse.move(vb2.x - 120, pane.y + pane.height - 60, { steps: 4 }); await page.mouse.up();
  await expect(menu.getByText('Search...', { exact: true })).toBeVisible();
  await expect(menu.getByText('Empty Latent Image', { exact: true })).toHaveCount(0);   // it gives no VAE
  const r0 = await reroutes.count();
  await menu.getByText('Add reroute', { exact: true }).click();
  await expect(reroutes).toHaveCount(r0 + 1);
  await expect(edges).toHaveCount(e0 + 1);   // the reroute now feeds vae, in place of the link that was there

  // a middle click on a socket: a reroute beside it, linked
  const ob2 = (await out.boundingBox())!;
  await page.mouse.click(ob2.x + ob2.width / 2, ob2.y + ob2.height / 2, { button: 'middle' });
  await expect(reroutes).toHaveCount(r0 + 2);
  await expect(edges).toHaveCount(e0 + 2);
});

test('a bar over the selected nodes, as ComfyUI\'s: delete, color, group, convert, bypass, run the selected outputs, more', async ({ page }) => {
  await page.locator('[data-i]').first().click({ button: 'right' });
  await openInCanvas(page);
  const bar = page.getByRole('toolbar', { name: 'Selected nodes' });
  await expect(bar).toHaveCount(0);
  const ks = nodes(page).filter({ hasText: 'KSampler' }).first();
  await ks.locator('header').click({ position: { x: 60, y: 8 } });
  await expect(bar).toBeVisible();
  const kb = (await ks.boundingBox())!, bb = (await bar.boundingBox())!;
  expect(bb.y + bb.height).toBeLessThanOrEqual(kb.y);               // above the node
  await expect(bar.getByRole('button', { name: 'Run the selected outputs' })).toHaveCount(0);   // a sampler is no output
  await bar.getByRole('button', { name: 'Bypass' }).click();
  await expect(ks.getByText('bypass')).toBeVisible();
  await bar.getByRole('button', { name: 'Color' }).click();
  await page.getByRole('menu').getByText('Red', { exact: true }).click();
  const save = nodes(page).filter({ hasText: 'Save Image' }).first();
  await save.locator('header').click({ position: { x: 60, y: 8 } });
  await page.keyboard.down('Shift'); await ks.locator('header').click({ position: { x: 60, y: 8 } }); await page.keyboard.up('Shift');
  await expect(bar.getByRole('button', { name: 'Delete 2 nodes' })).toBeVisible();
  await bar.getByRole('button', { name: 'Group' }).click();
  await expect(page.locator('.react-flow__node-group')).toHaveCount(1);
  // the nodes are still selected, and their bar may cover the group's title, as it depends on the font's width:
  // the selection cleared first, as a person would, so the title is reachable whatever the fonts
  const empty = (await page.locator('.react-flow__pane').boundingBox())!;
  await page.mouse.click(empty.x + 600, empty.y + empty.height - 80);   // empty canvas
  await expect(bar).toHaveCount(0);
  await page.locator('.react-flow__node-group').getByText('Group', { exact: true }).dblclick();   // its title: renamed there
  await page.keyboard.type('Ending');
  await page.keyboard.press('Enter');
  await expect(page.locator('.react-flow__node-group').getByText('Ending', { exact: true })).toBeVisible();
  await save.locator('header').click({ position: { x: 60, y: 8 } });
  const started = page.waitForResponse(r => r.url().endsWith('/api/canvas/run'));
  await bar.getByRole('button', { name: 'Run the selected outputs' }).click();
  const answer = await started, body = await answer.json();
  expect(answer.status(), JSON.stringify(body)).toBe(200);
  const { prompt_id } = body;
  await page.request.post('/api/queue/cancel', { data: { ids: [prompt_id] } });
  await page.mouse.click(5, 300);
  await expect(bar).toHaveCount(0);
});

test('Tab moves through a node\'s fields in order before leaving the node', async ({ page }) => {
  await page.locator('[data-i]').first().click({ button: 'right' });
  await openInCanvas(page);
  const ks = nodes(page).filter({ hasText: 'KSampler' }).first();
  const seed = ks.getByRole('textbox', { name: 'seed' });
  const b = (await seed.boundingBox())!;
  await page.mouse.click(b.x + b.width / 2, b.y + b.height / 2);
  await expect(seed).toBeFocused();
  const order = [];
  for (let i = 0; i < 6; i++) { await page.keyboard.press('Tab'); order.push(await page.evaluate(() => document.activeElement?.getAttribute('aria-label'))); }
  expect(order.filter(x => ['steps', 'cfg', 'sampler_name', 'scheduler', 'denoise'].includes(x ?? ''))).toEqual(['steps', 'cfg', 'sampler_name', 'scheduler', 'denoise']);
  await expect(ks.getByRole('textbox', { name: 'denoise' })).toBeFocused();   // still in the sampler
  // a narrow node: the field's + stays inside it
  const lora = nodes(page).filter({ hasText: 'Load LoRA' }).first(), lb = (await lora.boundingBox())!;
  const plus = (await lora.getByRole('button', { name: 'More strength_model' }).boundingBox())!;
  expect(plus.x + plus.width).toBeLessThanOrEqual(lb.x + lb.width);
});

test("ComfyUI's canvas toolbar: select or hand, the minimap, the links", async ({ page }) => {
  await page.locator('[data-i]').first().click({ button: 'right' });
  await openInCanvas(page);
  const node = nodes(page).filter({ hasText: 'KSampler' }).first();
  await expect(node).toBeVisible();

  await page.getByRole('button', { name: 'Hide minimap' }).click();
  await expect(page.locator('.react-flow__minimap')).toHaveCount(0);
  await page.keyboard.press('Alt+Shift+M');
  await expect(page.locator('.react-flow__minimap')).toBeVisible();

  await page.getByRole('button', { name: 'Hide links' }).click();
  await expect(page.locator('.react-flow__edge').first()).toBeHidden();
  await page.getByRole('button', { name: 'Show links' }).click();
  await expect(page.locator('.react-flow__edge').first()).toBeVisible();

  await page.getByRole('button', { name: 'Hand' }).click();  // only panning: a node stays where it is
  const other = nodes(page).filter({ hasText: 'VAE Decode' }).first();
  const gap = async () => (await node.boundingBox())!.x - (await other.boundingBox())!.x, before = await gap();
  const b = (await node.locator('header').boundingBox())!;
  await page.mouse.move(b.x + 40, b.y + b.height / 2); await page.mouse.down();
  await page.mouse.move(b.x + 140, b.y + 80, { steps: 5 }); await page.mouse.up();
  expect((await node.boundingBox())!.x).not.toBeCloseTo(b.x, 0);   // the whole canvas moved
  expect(await gap()).toBeCloseTo(before, 0);   // the node with it, not on its own
  await expect(node).not.toHaveClass(/selected/);
  await page.keyboard.press('v');
  await expect(page.getByRole('button', { name: 'Hand' })).toBeVisible();
});

test('a node is dragged by its title like the rest of its bar; the toolbox is away while it moves', async ({ page }) => {
  await page.locator('[data-i]').first().click({ button: 'right' });
  await openInCanvas(page);
  const node = nodes(page).filter({ hasText: 'Save Image' }).first(), title = node.locator('[data-title]'), box = page.getByRole('toolbar', { name: 'Selected nodes' });
  await node.locator('header').click({ position: { x: 60, y: 6 } });
  await expect(box).toBeVisible();
  const was = (await node.boundingBox())!, t = (await title.boundingBox())!;
  await page.mouse.move(t.x + t.width / 2, t.y + t.height / 2);  // on the words themselves
  await page.mouse.down();
  await page.mouse.move(t.x + t.width / 2 + 30, t.y + 40, { steps: 4 });
  await expect(box).toHaveCount(0);
  await page.mouse.move(t.x + t.width / 2 + 60, t.y + 80, { steps: 4 });
  await page.mouse.up();
  const now = (await node.boundingBox())!;
  expect(now.x - was.x).toBeGreaterThan(40);
  expect(now.y - was.y).toBeGreaterThan(40);
  await expect(box).toBeVisible();  // back when the node is dropped
  await expect(node.getByLabel('Title')).toHaveCount(0);  // a drag is not a rename
  await title.dblclick();
  await expect(page.getByRole('textbox', { name: 'Title' })).toBeVisible();  // a double click still is
});

test('a missing model downloaded from the canvas is seen there once it is in, even with no events coming through', async ({ browser }) => {
  const ctx = await browser.newContext({ serviceWorkers: 'block', viewport: { width: 1440, height: 900 } });  // the page's own requests, seen by the test
  const page = await ctx.newPage();
  await page.route('**/api/events', () => { /* held: never answered */ });  // a proxy that holds the page's events back: the list of downloads still tells
  await page.goto('/');
  await page.getByRole('tab', { name: 'Canvas' }).click();
  await page.getByRole('button', { name: 'Open', exact: true }).click();
  const chooser = page.waitForEvent('filechooser');
  await page.getByRole('menu').getByText('From file...').click();
  const lora = { id: 1, type: 'LoraLoaderModelOnly', pos: [0, 0], size: [300, 100], flags: {}, order: 0, mode: 0,
    inputs: [{ name: 'model', type: 'MODEL', link: null }], outputs: [{ name: 'MODEL', type: 'MODEL', links: [] }],
    properties: { models: [{ name: 'cafe_style_v2.safetensors', url: 'https://civitai.com/api/download/models/111', directory: 'loras' }] },
    widgets_values: ['cafe_style_v2.safetensors', 1] };
  const wf = { last_node_id: 1, last_link_id: 0, links: [], groups: [], version: 0.4, nodes: [lora] };
  await (await chooser).setFiles({ name: 'lora.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(wf)) });
  await expect(page.getByText('model missing')).toBeVisible();
  await page.getByRole('button', { name: 'Get...' }).click();
  await page.getByRole('dialog', { name: 'Missing models' }).getByRole('button', { name: 'Download', exact: true }).click();
  await expect(page.getByText('model downloading')).toBeVisible();
  await expect(page.getByText(/model (missing|downloading)/)).toBeHidden({ timeout: 10_000 });  // in: nothing to reload
  await ctx.close();
});

test('the canvas comes back where the view was, after another tab of the app or a reload', async ({ page }) => {
  await page.getByRole('tab', { name: 'Canvas' }).click();
  await page.getByRole('button', { name: 'Open', exact: true }).click();
  const chooser = page.waitForEvent('filechooser');
  await page.getByRole('menu').getByText('From file...').click();
  await (await chooser).setFiles({ name: 'job.json', mimeType: 'application/json', buffer: Buffer.from(JSON.stringify(JOB)) });
  await expect(nodes(page)).toHaveCount(7);
  const view = page.locator('.react-flow__viewport');
  const fitted = await view.getAttribute('style');
  const pane = (await page.locator('.react-flow__pane').boundingBox())!;
  await page.mouse.move(pane.x + pane.width / 2, pane.y + pane.height / 2);
  await page.mouse.wheel(0, -300);  // zoomed in
  await expect.poll(() => view.getAttribute('style')).not.toBe(fitted);
  await page.waitForTimeout(300);  // the move ended
  const moved = await view.getAttribute('style');

  await page.getByRole('tab', { name: 'Gallery' }).click();
  await page.getByRole('tab', { name: 'Canvas' }).click();
  await expect(nodes(page)).toHaveCount(7);
  await expect.poll(() => view.getAttribute('style')).toBe(moved);
  await page.waitForTimeout(800);  // the storage writes calmly
  await page.reload();
  await expect(nodes(page)).toHaveCount(7);
  await expect.poll(() => view.getAttribute('style')).toBe(moved);
});

test('a large workflow opens at once and fills in: every node a box where it will be, drawn in batches, with how many are to come', async ({ page }) => {
  // hundreds of nodes drawn together and hidden until each was measured kept the page busy, with nothing to see,
  // for half a minute (400 nodes) to minutes (1200)
  const nodesOf = Array.from({ length: 300 }, (_, i) => ({ id: i + 1, type: 'Note', pos: [(i % 25) * 340, Math.floor(i / 25) * 220], size: [300, 160],
    flags: {}, order: i, mode: 0, inputs: [], outputs: [], properties: {}, widgets_values: [`note ${i + 1}`] }));
  const text = JSON.stringify({ last_node_id: 300, last_link_id: 0, nodes: nodesOf, links: [], groups: [], config: {}, extra: {}, version: 0.4 });
  await page.goto('/');
  await page.getByRole('tab', { name: 'Canvas' }).click();
  await page.waitForSelector('.react-flow__pane');
  await page.evaluate(text => {
    const seen = (window as unknown as { seen: { boxes: number; drawn: number; said: string }[] }).seen = [] as { boxes: number; drawn: number; said: string }[];
    const look = () => {
      seen.push({ boxes: document.querySelectorAll('[class*="toComeAll"] > div').length,
        drawn: [...document.querySelectorAll<HTMLElement>('.react-flow__node-comfy')].filter(n => getComputedStyle(n).visibility !== 'hidden').length,
        said: document.querySelector('[role="status"][class*="drawing"]')?.textContent ?? '' });
      if (seen.length < 2000) requestAnimationFrame(look);
    };
    requestAnimationFrame(look);
    const dt = new DataTransfer();
    dt.items.add(new File([text], 'large.json', { type: 'application/json' }));
    document.querySelector('.react-flow')!.parentElement!.dispatchEvent(new DragEvent('drop', { bubbles: true, cancelable: true, dataTransfer: dt }));
  }, text);
  await expect(nodes(page)).toHaveCount(300, { timeout: 60_000 });
  await expect(page.getByRole('status').filter({ hasText: 'Drawing nodes' })).toHaveCount(0);
  await expect(page.locator('[class*="toCome"]')).toHaveCount(0);
  const seen = await page.evaluate(() => (window as unknown as { seen: { boxes: number; drawn: number; said: string }[] }).seen);
  const part = seen.filter(f => f.drawn > 0 && f.drawn < 300);
  expect(part.length).toBeGreaterThan(1);                                    // it filled in over several paints (a busy machine skips frames: fewer seen)
  expect(part.every(f => f.boxes + f.drawn >= 300)).toBe(true);              // every node there from the first: seen, or its box
  expect(part[0].said).toMatch(/^Drawing nodes: \d+ of 300$/);
  expect(part[0].drawn).toBeLessThan(150);                                   // the first paints a batch or two, not the lot
  const counts = part.map(f => f.drawn);
  expect(counts).toEqual([...counts].sort((a, b) => a - b));                 // and never fewer than before
});
