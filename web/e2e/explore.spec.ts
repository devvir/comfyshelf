// The Explore tab: models at the sites (tests/e2e_server.py stands in for them), a model's window with its trigger
// words, files and pictures, and a download into the models folder.
import { expect, test } from './fixtures';

test.beforeEach(async ({ page }) => {
  page.on('dialog', d => { throw new Error(`native ${d.type()} dialog: ${d.message()}`); });
  page.on('pageerror', e => { throw e; });
  await page.goto('/');
  await page.getByRole('tab', { name: 'Explore' }).click();
});

test('models browsed, one opened, its file downloaded', async ({ page }) => {
  await expect(page.getByTitle('Cafe Style')).toBeVisible();
  await expect(page.getByTitle('Street Realism XL')).toContainText('2.1M');
  await page.getByLabel('Search models').fill('street');
  await page.getByLabel('Search models').press('Enter');
  await expect(page.getByTitle('Cafe Style')).toHaveCount(0);
  await page.getByLabel('Search models').fill('');
  await page.getByTitle('Cafe Style').click();

  const model = page.getByRole('dialog', { name: 'Cafe Style' });
  await expect(model.getByText('cafestyle')).toBeVisible();
  await expect(model.getByText('cafe_style_v2.safetensors')).toBeVisible();
  await expect(model.getByText('By the author')).toBeVisible();
  await expect(model.getByText('By the community')).toBeVisible();
  await model.getByTitle('How it was generated').first().click();  // a picture, large, over the model, and what made it
  const shown = page.getByRole('dialog', { name: 'By the author' });
  await expect(shown.getByText('a quiet cafe, morning light')).toBeVisible();
  await expect(shown.getByText('1 of 5')).toBeVisible();  // the author's three, then the community's two
  await page.setViewportSize({ width: 1280, height: 420 });  // the picture fits its frame, whole, once loaded too
  const pic = shown.locator('img[data-main]');
  await expect(pic).toHaveJSProperty('complete', true);
  await expect.poll(async () => { const [a, b] = [await pic.boundingBox(), await pic.locator('..').boundingBox()];
    return !!a && !!b && a.height > 20 && a.y >= b.y - 1 && a.y + a.height <= b.y + b.height + 1; }).toBe(true);
  await page.setViewportSize({ width: 1280, height: 720 });
  await shown.getByRole('button', { name: 'Next' }).click();
  await expect(shown.getByText('2 of 5')).toBeVisible();
  await expect(shown.getByText('a girl reading by a window')).toBeVisible();  // nothing came with it in the list: the site was asked about this picture
  await page.keyboard.press('ArrowLeft');
  await page.keyboard.press('ArrowLeft');
  await expect(page.getByRole('dialog', { name: 'By the community' }).getByText('5 of 5')).toBeVisible();  // round to the last
  await page.keyboard.press('Escape');
  await expect(page.getByRole('dialog', { name: 'By the community' })).toHaveCount(0);
  await expect(model).toBeVisible();  // the model's window stays

  await model.getByLabel('Version').click();  // an older version: its file is in the models folder already
  await page.getByRole('option', { name: /v1/ }).click();
  await expect(model.getByText('cafe_style_v1.safetensors')).toBeVisible();
  await expect(model.getByText('Installed')).toBeVisible();
  await expect(model.getByRole('button', { name: 'Download', exact: true })).toHaveCount(0);

  await model.getByLabel('Version').click();
  await page.getByRole('option', { name: /v2/ }).click();
  await model.getByRole('button', { name: 'Download', exact: true }).click();
  await expect(model.getByText('Installed')).toBeVisible({ timeout: 10_000 });  // arrived
  await page.keyboard.press('Escape');
  await page.getByRole('tab', { name: 'Gallery' }).click();  // the downloads are the app's: in the top bar, on every tab
  await page.getByRole('contentinfo', { name: 'Status' }).getByRole('button', { name: /Downloads/ }).click();
  await expect(page.getByTitle('loras/SDXL/cafe_style_v2.safetensors')).toBeVisible();  // in its family's folder
});

test("a picture's making on the canvas: a plain workflow from what was shared", async ({ page }) => {
  await page.getByTitle('Cafe Style').click();
  await page.getByRole('dialog', { name: 'Cafe Style' }).getByTitle('How it was generated').first().click();
  await page.getByRole('dialog', { name: 'By the author' }).getByRole('button', { name: 'Open in canvas' }).click();
  await expect(page.getByRole('tab', { name: 'Canvas' })).toHaveAttribute('aria-selected', 'true');
  await expect(page.getByText('The site shared only the prompt and settings.', { exact: false })).toBeVisible();
  const nodes = page.locator('.react-flow__node-comfy');
  await expect(nodes.filter({ hasText: 'Load LoRA' })).toBeVisible();  // the model is a LoRA: on the way in
  await expect.poll(() => page.$$eval('.react-flow__node-comfy textarea', els => els.map(e => (e as HTMLTextAreaElement).value))).toContain('a quiet cafe, morning light');
});

test("a picture's making, into a new task", async ({ page }) => {
  await page.getByTitle('Cafe Style').click();
  const model = page.getByRole('dialog', { name: 'Cafe Style' });
  await model.getByTitle('How it was generated').first().click();
  await page.getByRole('dialog', { name: 'By the author' }).getByRole('button', { name: 'New task...' }).click();
  const task = page.getByRole('dialog').filter({ hasText: 'New task' });
  await expect(task.getByRole('textbox').first()).toHaveValue('a quiet cafe, morning light');
  await expect(task.getByRole('textbox').nth(1)).toHaveValue('blurry');
  const row = (label: string) => task.locator('label', { hasText: label }).locator('xpath=following::input[1]');
  await expect(row('Steps')).toHaveValue('28');
  await task.getByRole('button', { name: 'More settings' }).click();  // the sampler: kept in More settings by default
  const more = page.getByRole('dialog', { name: 'More settings' });
  const moreRow = (label: string) => more.locator('label', { hasText: label }).locator('xpath=following::input[1]');
  await expect(moreRow('Sampler')).toHaveValue('euler_ancestral');
  await more.getByRole('button', { name: 'Done' }).click();
  await expect(task.getByPlaceholder('1-100, 250')).toHaveValue('7');
  await task.getByRole('button', { name: 'Queue 1 job' }).click();
  await expect(task.getByText('1 already queued')).toBeVisible();
  await task.getByRole('button', { name: 'Close', exact: true }).click();
  await page.getByRole('tab', { name: /Queue/ }).click();
  await expect(page.getByText('a quiet cafe, morning light').first()).toBeVisible();
});

test('a picture whose list came without details: the site is asked about that picture, and a new task takes what it says', async ({ page }) => {
  await page.getByTitle('Cafe Style').click();
  const model = page.getByRole('dialog', { name: 'Cafe Style' });
  await model.getByTitle('How it was generated').nth(1).click();  // the second picture: nothing came with it in the model's list
  const shot = page.getByRole('dialog', { name: 'By the author' });
  await expect(shot.getByText('a girl reading by a window')).toBeVisible();
  await expect(shot.getByText('CyberRealisticXL_V2 · LCM Exponential · 8 steps · CFG 1.5 · seed 124428233 · 896x1152 · hires 1.5×, 8 steps, denoise 0.15, 4x_NickelbackFS')).toBeVisible();
  await shot.getByRole('button', { name: 'New task...' }).click();
  const task = page.getByRole('dialog').filter({ hasText: 'New task' });
  await expect(task.getByRole('textbox').first()).toHaveValue('a girl reading by a window');
  await expect(task.getByRole('textbox').nth(1)).toHaveValue('lowres, bad hands');
  const row = (label: string) => task.locator('label', { hasText: label }).locator('xpath=following::input[1]');
  await expect(row('Steps')).toHaveValue('8');
  await expect(row('CFG')).toHaveValue('1.5');
  await task.getByRole('button', { name: 'More settings' }).click();
  const more = page.getByRole('dialog', { name: 'More settings' });
  const moreRow = (label: string) => more.locator('label', { hasText: label }).locator('xpath=following::input[1]');
  await expect(moreRow('Sampler')).toHaveValue('lcm');
  await expect(moreRow('Scheduler')).toHaveValue('exponential');
  await more.getByRole('button', { name: 'Done' }).click();
  await expect(task.getByPlaceholder('1-100, 250')).toHaveValue('124428233');
});

test('the models here, identified', async ({ page }) => {
  await page.getByText('Installed', { exact: true }).click();
  const file = page.getByTitle('loras/cafe_style_v1.safetensors');
  await expect(file).toBeDisabled();  // not known yet: a name, nothing to open
  await expect(file).toContainText('LoRA');  // its kind, as the other sites say it
  await expect(page.getByLabel('Kind').first()).toHaveValue('Any kind');
  await page.getByRole('button', { name: 'Identify' }).click();
  const sure = page.getByRole('dialog', { name: 'Identify your models?' });
  await expect(sure).toContainText('Only a fingerprint of each file is sent.');
  await sure.getByRole('button', { name: 'Identify' }).click();
  await expect(file).toContainText('Cafe Style', { timeout: 10_000 });
  await expect(file).toContainText('Update');  // the site has a newer version
  await file.click();
  await expect(page.getByRole('dialog', { name: 'Cafe Style' }).getByText('cafestyle')).toBeVisible();
});

test('pages load on their own until the screen is full; no line says the list ended', async ({ page }) => {
  await page.getByLabel('Search models').fill('many');
  await page.getByLabel('Search models').press('Enter');
  await expect(page.getByTitle('Many 8')).toBeVisible();  // all four pages: two cards each do not fill a screen
  await expect(page.getByRole('button', { name: 'More' })).toHaveCount(0);
  await expect(page.getByText('That is all.')).toHaveCount(0);
});

test('the other site', async ({ page }) => {
  await page.getByText('Hugging Face', { exact: true }).click();
  await page.getByTitle('flux-dev').click();
  const model = page.getByRole('dialog', { name: 'flux-dev' });
  await expect(model.getByText('Needs an account')).toBeVisible();
  await expect(model.getByText('flux1-dev.safetensors')).toBeVisible();
});

test('on a phone', async ({ page }) => {
  await page.addLocatorHandler(page.getByLabel('Live preview'), () => page.getByRole('button', { name: 'Minimise preview' }).click());  // a job left running
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByTitle('Cafe Style').click();
  const box = await page.getByRole('dialog', { name: 'Cafe Style' }).boundingBox();
  expect(box!.width).toBe(390);  // the model fills the screen
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});

test('the NSFW switch: in the Explorer where the setting allows adult content, off by default, kept', async ({ page, request }) => {
  await expect(page.getByTitle('Cafe Style')).toBeVisible();
  await expect(page.getByLabel('NSFW')).toHaveCount(0);  // the setting off: SFW only, no switch
  await request.put('/api/prefs', { data: { key: 'comfy.explore.adult', value: true } });
  try {
    await page.reload();
    await page.getByRole('tab', { name: 'Explore' }).click();
    const nsfw = page.getByRole('switch', { name: 'NSFW' });
    await expect(nsfw).not.toBeChecked();
    const asked = page.waitForRequest(r => r.url().includes('/api/explore/models') && r.url().includes('nsfw=true'));
    await nsfw.click({ force: true });
    await asked;
    await page.reload();
    await page.getByRole('tab', { name: 'Explore' }).click();
    await expect(page.getByRole('switch', { name: 'NSFW' })).toBeChecked();  // kept in this browser
  } finally {
    await request.put('/api/prefs', { data: { key: 'comfy.explore.adult', value: null } });
  }
});

test('a version for the base model filtered by opens first', async ({ page }) => {
  await page.getByRole('combobox', { name: 'Base model' }).click();
  await page.getByRole('option', { name: 'SD 1.5', exact: true }).click();
  await page.getByTitle('Cafe Style').click();
  const model = page.getByRole('dialog', { name: 'Cafe Style' });
  await expect(model.getByLabel('Version')).toHaveValue(/v1/);   // not the newest (SDXL): the one for SD 1.5
  await expect(model.getByText('cafe_style_v1.safetensors')).toBeVisible();
});

test('a download a site refuses without a key: where to make one, where it goes, then Retry; a failed one can be removed', async ({ page, request }) => {
  await page.getByTitle('Street Realism XL').click();
  const model = page.getByRole('dialog', { name: 'Street Realism XL' });
  await model.getByRole('button', { name: 'Download', exact: true }).click();
  await expect(model.getByText('Civitai asks for an API key to download this file.')).toBeVisible();
  await expect(model.getByRole('link', { name: 'account page' })).toHaveAttribute('href', 'https://civitai.com/user/account');
  // removed: off the list, and the file can be downloaded again
  await model.getByRole('button', { name: 'Remove' }).click();
  await expect(model.getByText('Civitai asks for an API key')).toHaveCount(0);
  await model.getByRole('button', { name: 'Download', exact: true }).click();
  await expect(model.getByText('Civitai asks for an API key to download this file.')).toBeVisible();
  // Settings opens where the key goes
  await model.getByRole('button', { name: 'Open Settings' }).click();
  const settings = page.getByRole('dialog', { name: 'Settings' });
  await expect(settings.getByText('Civitai API key')).toBeVisible();
  await settings.getByText('Civitai API key').click({ trial: true });   // over the model's window, not hidden under it
  await page.keyboard.press('Escape');
  await expect(settings).toHaveCount(0);
  await expect(model).toBeVisible();   // Settings closed: back where the notice was
  expect((await request.put('/api/prefs', { data: { key: 'comfy.tokens.civitai', value: 'right-key' } })).ok()).toBeTruthy();
  try {
    await model.getByRole('button', { name: 'Retry' }).click();
    await expect(model.getByText('Installed')).toBeVisible({ timeout: 10_000 });
  } finally {
    await request.put('/api/prefs', { data: { key: 'comfy.tokens.civitai', value: null } });
  }
});

test('Explore keeps its search, filters and results when another tab is visited', async ({ page }) => {
  await page.getByLabel('Search models').fill('street');
  await page.keyboard.press('Enter');
  await expect(page.getByTitle('Street Realism XL')).toBeVisible();
  await expect(page.getByTitle('Cafe Style')).toHaveCount(0);
  await page.getByRole('combobox', { name: 'Base model' }).click();
  await page.getByRole('option', { name: 'SDXL 1.0', exact: true }).click();
  await page.getByRole('tab', { name: 'Gallery' }).click();
  await page.getByRole('tab', { name: 'Explore' }).click();
  await expect(page.getByLabel('Search models')).toHaveValue('street');
  await expect(page.getByRole('combobox', { name: 'Base model' })).toHaveValue('SDXL 1.0');
  await expect(page.getByTitle('Street Realism XL')).toBeVisible();
  await expect(page.getByTitle('Cafe Style')).toHaveCount(0);
  await page.reload();   // the search and filters are kept across visits too
  await page.getByRole('tab', { name: 'Explore' }).click();
  await expect(page.getByLabel('Search models')).toHaveValue('street');
});

test('a file that needs more memory than this machine has is marked, with the version that takes less in its tooltip', async ({ page }) => {
  await page.route('**/api/explore/model?*', async r => {
    const res = await r.fetch(), body = await res.json();
    Object.assign(body.versions[0].files[0], { heavy: true, cost: 'This model needs about 57 GB of card memory, and the largest card has 32 GB. cafe-Q8.gguf takes less.' });
    await r.fulfill({ response: res, json: body });
  });
  await page.getByTitle('Cafe Style').click();
  const mark = page.getByRole('dialog', { name: 'Cafe Style' }).getByText('Needs more memory', { exact: true });
  await expect(mark).toBeVisible();
  await expect(mark).toHaveAttribute('title', /cafe-Q8\.gguf takes less/);
});
