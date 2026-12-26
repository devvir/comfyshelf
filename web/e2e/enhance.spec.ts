// Enhance from the image menu: every kind opens its own window; Ctrl+click queues at once without one, Shift+click
// at the top; several images selected are enhanced together. The jobs wait in the queue (paused).
import { expect, test, type APIRequestContext, type Page } from './fixtures';

test.beforeEach(async ({ page, request }) => {
  page.on('dialog', d => { throw new Error(`native ${d.type()} dialog: ${d.message()}`); });
  page.on('pageerror', e => { throw e; });
  await request.put('/api/queue/paused', { data: { paused: true } });
  await page.goto('/');
  await expect(page.getByText('28 images', { exact: true })).toBeVisible();
});
test.afterEach(async ({ request }) => {
  const ids = (await (await request.get('/api/queue/ids')).json()).ids;
  if (ids.length) await request.post('/api/queue/cancel', { data: { ids } });
  await request.put('/api/queue/paused', { data: { paused: false } });
});

const cards = (page: Page) => page.locator('[data-gallery] [data-i]');
const waiting = async (request: APIRequestContext) => (await (await request.get('/api/queue')).json()).pending as { id: string; task: string }[];
async function enhanceMenu(page: Page, i: number, label = 'Enhance') {
  await cards(page).nth(i).click({ button: 'right' });
  await page.getByRole('menu').first().getByText(label, { exact: true }).hover();
  return page.getByRole('menu', { name: label });
}

test('each kind of enhancement opens its own window, which says what it needs or queues one job', async ({ page, request }) => {
  for (const kind of ['Face', 'Textures', 'Upscale', 'Everything']) {
    const sub = await enhanceMenu(page, 2);
    await sub.getByRole('menuitem', { name: `${kind}...` }).click();
    const win = page.getByRole('dialog', { name: new RegExp(`^Enhance · ${kind}`) });
    await expect(win, kind).toBeVisible();
    const queue = win.getByRole('button', { name: 'Queue', exact: true });
    await expect(queue).toBeVisible();
    if (await queue.isEnabled()) {
      const before = (await waiting(request)).length;
      await queue.click();
      await expect(page.getByText(new RegExp(`^1 ${kind} job queued\\.`))).toBeVisible({ timeout: 15_000 });  // a toast: shown once the server answers
      await expect(win).toHaveCount(0);
      await expect.poll(async () => (await waiting(request)).length).toBe(before + 1);
    } else {
      // what stops it is said, with a way to get it
      await expect(win.getByRole('button', { name: /Download|Install/ }).first(), kind).toBeVisible();
      await win.getByRole('button', { name: 'Close', exact: true }).click();
      await expect(win).toHaveCount(0);
    }
  }
});

test('Ctrl+click queues the enhancement at once, at the end; Shift+click at the top; no window either way', async ({ page, request }) => {
  const it = (await (await request.get('/api/images', { params: { limit: 1, meta: 'with' } })).json()).items[0];
  await request.post('/api/gen/submit', { data: { image_id: it.id, seed_mode: 'list', seed_spec: '71001-71002' } });
  let sub = await enhanceMenu(page, 4);
  await sub.getByRole('menuitem', { name: 'Textures...' }).click({ modifiers: ['Control'] });
  await expect(page.getByRole('dialog', { name: /^Enhance/ })).toHaveCount(0);
  await expect.poll(async () => (await waiting(request)).length).toBe(3);
  const last = (await waiting(request))[2];
  expect(last.task).toMatch(/Textures/);
  sub = await enhanceMenu(page, 5);
  await sub.getByRole('menuitem', { name: 'Textures...' }).click({ modifiers: ['Shift'] });
  await expect.poll(async () => (await waiting(request)).length).toBe(4);
  expect((await waiting(request))[0].task).toMatch(/Textures/);
  await expect(page.getByRole('dialog', { name: /^Enhance/ })).toHaveCount(0);
});

test('several images selected are enhanced together: the menu counts them and one job each is queued', async ({ page, request }) => {
  for (const k of [1, 2, 3]) { await cards(page).nth(k).hover(); await cards(page).nth(k).locator('[data-select]').click(); }
  const sub = await enhanceMenu(page, 2, 'Enhance 3 images');
  await expect(sub.getByRole('menuitem', { name: 'Inpaint...' })).toHaveCount(0);  // one picture at a time, on the canvas
  await sub.getByRole('menuitem', { name: 'Textures...' }).click();
  const win = page.getByRole('dialog', { name: /^Enhance · Textures/ });
  await expect(win).toBeVisible();
  await win.getByRole('button', { name: 'Queue 3', exact: true }).click();
  await expect(page.getByText(/^3 images accepted\. Their jobs are being added to the queue\.$/)).toBeVisible();
  await expect.poll(async () => (await waiting(request)).length).toBe(3);
});

const heavy = { text: 'This job needs about 80 GB of memory, and the machine has 64 GB. It may run slowly or fail.', use: {} as Record<string, string> };

test('Enhance says what a job asks of the machine, for the settings as they stand', async ({ page }) => {
  await page.route('**/api/enhance/plan', r => r.fulfill({ json: { memory: r.request().postDataJSON().sampling.steps === 77 ? heavy : null } }));
  const sub = await enhanceMenu(page, 2);
  await sub.getByRole('menuitem', { name: 'Textures...' }).click();
  const win = page.getByRole('dialog', { name: /^Enhance · Textures/ }), note = win.locator('[data-memory]');
  const steps = win.getByLabel('Steps', { exact: true });
  await expect(steps).toBeVisible();
  await expect(note).toHaveCount(0);
  await steps.fill('77');
  await expect(note).toHaveText(heavy.text);
  await expect(win.getByRole('button', { name: 'Queue', exact: true })).toBeEnabled();  // said, not forbidden
  await steps.fill('12');
  await expect(note).toHaveCount(0);
});

test("a template's window offers the version of its model that takes less, and puts it in its field", async ({ page }) => {
  const [big, small] = ['Wan/wan_high_fp16.safetensors', 'Wan/wan_high_fp8_scaled.safetensors'];
  await page.route(/\/api\/apply\/\d+\/settings\?/, r => r.fulfill({ json: { title: 'Image to video', menu: 'Image to video', missing: [], seed: null, archived: [],
    settings: [{ name: 'Model', kind: 'COMBO', value: big, options: [big, small] }, { name: 'Steps', kind: 'INT', value: 4 }] } }));
  await page.route('**/api/apply/plan', r => r.fulfill({ json: { memory: r.request().postDataJSON().values.Model === small ? null : { ...heavy, use: { [big]: small } } } }));
  const sub = await enhanceMenu(page, 2);
  await sub.getByRole('menuitem', { name: 'Restore photograph...' }).click();
  const win = page.getByRole('dialog').filter({ hasText: 'Image to video' });
  await expect(win.locator('[data-memory]')).toContainText('80 GB');
  await win.getByRole('button', { name: 'Use the lighter file' }).click();
  await expect(win.getByLabel('Model', { exact: true })).toHaveValue(/fp8_scaled/);
  await expect(win.locator('[data-memory]')).toHaveCount(0);
});

test('Esc closes a window at once, also while the menu it was opened from is still fading out', async ({ page }) => {
  await page.addStyleTag({ content: '[role="menu"] { transition-duration: 4s !important; }' });
  const sub = await enhanceMenu(page, 2);
  await sub.getByRole('menuitem', { name: 'Textures...' }).click();
  const win = page.getByRole('dialog', { name: /^Enhance/ });
  await expect(win).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(win).toHaveCount(0, { timeout: 2000 });
});
