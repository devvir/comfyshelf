// The New task window from an image: the seeds (this same one, random, a list), the settings and size it queues,
// queueing at the end or the top with the keys, where the prompt starts, and closing with changes. The jobs
// wait in the queue (paused), so what was queued is read back from the server.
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

type Job = { id: string; seed: number; steps: number; cfg: number; size: string };
const waiting = async (request: APIRequestContext): Promise<Job[]> => (await (await request.get('/api/queue')).json()).pending;
const task = (page: Page) => page.getByRole('dialog', { name: /New task/ });

/** New task from the first card's menu, once it has read the image and checked what it would queue. */
async function openTask(page: Page) {
  await page.locator('[data-gallery] [data-i]').first().click({ button: 'right' });
  await page.getByRole('menu').first().getByRole('menuitem', { name: 'New task...' }).click();
  await expect(task(page).getByRole('radiogroup', { name: 'Seeds' })).toBeVisible();
  await expect(task(page).getByText(/new jobs?/)).toBeVisible();
}
const seedList = async (page: Page, spec: string) => {
  await task(page).getByLabel('Seeds to use').fill(spec);
  await expect(task(page).getByText(/new jobs?/)).toBeVisible();
};

test('the seeds: this same seed is skipped as already made, a list queues each seed, random ones as many as asked', async ({ page, request }) => {
  await openTask(page);
  const seeds = task(page).getByRole('radiogroup', { name: 'Seeds' });
  await seeds.getByRole('radio', { name: /^This same seed/ }).check();
  await expect(task(page).getByText('0 new jobs')).toBeVisible();
  await expect(task(page).getByText('1 already exists')).toBeVisible();
  await expect(task(page).getByRole('button', { name: 'Nothing new' })).toBeDisabled();
  await seedList(page, '5-7, 9');
  await expect(seeds.getByRole('radio', { name: 'Seed range' })).toBeChecked();  // typing there picks it
  const queue = task(page).getByRole('button', { name: 'Queue 4 jobs' });
  await queue.click();
  await expect(task(page).getByText('4 already queued')).toBeVisible({ timeout: 20_000 });  // queued: the plan says so (the toast is gone in a few seconds)
  await expect.poll(async () => (await waiting(request)).map(j => j.seed)).toEqual([5, 6, 7, 9]);
  // queued: the same list again has nothing new
  await expect(task(page).getByRole('button', { name: 'Nothing new' })).toBeDisabled();
  await task(page).getByLabel('How many random seeds').fill('3');
  await expect(seeds.getByRole('radio', { name: 'Random seeds' })).toBeChecked();
  await task(page).getByRole('button', { name: 'Queue 3 jobs' }).click();
  await expect.poll(async () => (await waiting(request)).length).toBe(7);
});

test('Ctrl+Enter queues at the end, Shift+Enter at the top', async ({ page, request }) => {
  const it = (await (await request.get('/api/images', { params: { limit: 1, meta: 'with' } })).json()).items[0];
  await request.post('/api/gen/submit', { data: { image_id: it.id, seed_mode: 'list', seed_spec: '51001-51002' } });
  await openTask(page);
  await seedList(page, '52001');
  await page.keyboard.press('Shift+Enter');
  await expect(task(page).getByText('1 already queued')).toBeVisible({ timeout: 20_000 });  // queued: the plan says so (the toast is gone in a few seconds)
  await expect.poll(async () => (await waiting(request)).map(j => j.seed)).toEqual([52001, 51001, 51002]);
  await seedList(page, '52002');
  await page.keyboard.press('Control+Enter');
  await expect.poll(async () => (await waiting(request)).map(j => j.seed)).toEqual([52001, 51001, 51002, 52002]);
  // the button's own "at the top"
  await seedList(page, '52003');
  await task(page).getByRole('button', { name: 'Queue at the top' }).click();
  await expect.poll(async () => (await waiting(request)).map(j => j.seed)[0]).toBe(52003);
});

test('steps, CFG and size as set in the window are the queued job\'s', async ({ page, request }) => {
  await openTask(page);
  await task(page).getByRole('textbox', { name: 'Steps', exact: true }).fill('13');
  await task(page).getByRole('textbox', { name: 'CFG', exact: true }).fill('2.5');
  await task(page).getByLabel('Width').fill('640');
  await task(page).getByLabel('Height').fill('768');
  await seedList(page, '53001');
  await task(page).getByRole('button', { name: 'Queue 1 job' }).click();
  await expect(task(page).getByText('1 already queued')).toBeVisible({ timeout: 20_000 });  // queued: the plan says so (the toast is gone in a few seconds)
  await expect.poll(async () => (await waiting(request)).map(j => [j.seed, j.steps, j.cfg, j.size])).toEqual([[53001, 13, 2.5, '640×768']]);
});

test('closing: with nothing changed the window closes at once; with a change it asks, Keep editing keeps it, Discard closes it', async ({ page }) => {
  await openTask(page);
  await task(page).getByRole('button', { name: 'Close', exact: true }).click();
  await expect(task(page)).toBeHidden();
  await openTask(page);
  await page.keyboard.press('Escape');  // Esc: the same
  await expect(task(page)).toBeHidden();
  await openTask(page);
  await task(page).getByRole('textbox', { name: 'Steps', exact: true }).fill('21');
  await task(page).getByRole('button', { name: 'Close', exact: true }).click();
  const ask = page.getByRole('dialog', { name: 'Discard your changes?' });
  await expect(ask.getByText('Your changes to the prompt, model and settings will be lost.')).toBeVisible();
  await ask.getByRole('button', { name: 'Keep editing' }).click();
  await expect(ask).toBeHidden();
  await expect(task(page).getByRole('textbox', { name: 'Steps', exact: true })).toHaveValue('21');
  await task(page).getByRole('button', { name: 'Close', exact: true }).click();
  await ask.getByRole('button', { name: 'Discard' }).click();
  await expect(task(page)).toBeHidden();
  // queued as it is: nothing left to lose, so no question
  await openTask(page);
  await task(page).getByRole('textbox', { name: 'Steps', exact: true }).fill('22');
  await seedList(page, '54001');
  await task(page).getByRole('button', { name: 'Queue 1 job' }).click();
  await expect(task(page).getByText('1 already queued')).toBeVisible({ timeout: 20_000 });  // queued: the plan says so (the toast is gone in a few seconds)
  await task(page).getByRole('button', { name: 'Close', exact: true }).click();
  await expect(task(page)).toBeHidden();
});

test("where the prompt starts: Empty, then the image's prompt again", async ({ page }) => {
  await openTask(page);
  const positive = task(page).getByRole('textbox', { name: 'Prompt', exact: true });
  const was = await positive.inputValue();
  expect(was).toContain('35mm photo');
  const start = task(page).getByRole('combobox', { name: 'Start from' });
  await start.click();
  await page.getByRole('option', { name: 'Empty' }).click();
  await task(page).getByRole('button', { name: 'Apply' }).first().click();
  await expect(positive).toHaveValue('');
  await start.click();
  await page.getByRole('option', { name: "The image's prompt" }).click();
  await task(page).getByRole('button', { name: 'Apply' }).first().click();
  await expect(positive).toHaveValue(was);
});

test('another model picked in the window is the queued job\'s; Then enhance adds its steps to the same job', async ({ page, request }) => {
  await openTask(page);
  await task(page).getByRole('combobox', { name: 'Model' }).click();
  await page.getByRole('listbox').last().getByRole('option', { name: /cyberrealisticXL_v60/ }).click();
  await expect(task(page).getByText(/new jobs?/)).toBeVisible();
  await task(page).getByRole('group', { name: 'Then enhance' }).getByText('Upscale', { exact: true }).click();  // a chip
  await expect(task(page).getByText(/enhanced to \d+×\d+/)).toBeVisible();  // what it makes is said
  await seedList(page, '55001');
  await task(page).getByRole('button', { name: 'Queue 1 job' }).click();
  await expect(task(page).getByText('1 already queued')).toBeVisible({ timeout: 20_000 });  // queued: the plan says so (the toast is gone in a few seconds)
  await expect.poll(async () => (await (await request.get('/api/queue')).json()).pending.map((j: { model: string; task: string }) => j.model)).toEqual(['cyberrealisticXL_v60']);
  const job = (await (await request.get('/api/queue')).json()).pending[0];
  expect(job.task).toMatch(/Upscale/);
});

test('a family narrows the models and starts on one of its own; the first model comes back as it was changed', async ({ page }) => {
  await openTask(page);
  const field = (name: string) => task(page).getByRole('combobox', { name, exact: true });
  const steps = task(page).getByRole('textbox', { name: 'Steps', exact: true }), was = await steps.inputValue(), model = await field('Model').inputValue();
  await expect(field('Family')).toHaveValue('Any');
  await expect(field('Workflow')).toHaveCount(0);  // it follows the model: in More settings
  await steps.fill('13');
  await field('Family').click();
  const families = page.getByRole('listbox').last().getByRole('option');
  await expect(families.first()).toHaveText('Any');
  const other = (await families.allTextContents()).find(f => /^(Z-Image|Flux)/.test(f))!;
  await families.filter({ hasText: other }).first().click();
  await expect(field('Model')).not.toHaveValue(model);
  await expect(steps).not.toHaveValue('13');  // steps typed for one family are not the other's
  await field('Family').click();
  await families.filter({ hasText: /^Any$/ }).click();
  await field('Model').click();
  await families.filter({ hasText: new RegExp(`^${model}$`) }).click();
  await expect(field('Model')).toHaveValue(model);
  await expect(steps).toHaveValue('13');
  expect(was).not.toBe('13');
  await task(page).getByRole('button', { name: /More settings/ }).click();
  await expect(page.getByRole('dialog', { name: 'More settings' }).getByRole('combobox', { name: 'Workflow' })).toBeVisible();
});

test('your own saved workflow is offered under Custom, opens in the same form and is what the job uses', async ({ page, request }) => {
  const id = (await (await request.get('/api/images?limit=1')).json()).items[0].id;
  const wf = await (await request.get(`/api/canvas/image/${id}`)).json();
  expect((await request.put('/api/canvas/workflow', { data: { path: 'portraits/mine', workflow: wf } })).ok()).toBe(true);
  await openTask(page);
  await task(page).getByLabel('Prompt', { exact: true }).fill('a quiet harbour');
  await task(page).getByRole('button', { name: /More settings/ }).click();
  const more = page.getByRole('dialog', { name: 'More settings' }), workflow = more.getByRole('combobox', { name: 'Workflow' });
  await workflow.click();
  const list = page.getByRole('listbox').last();
  await expect(list.getByText('Custom', { exact: true })).toBeVisible();
  await list.getByRole('option', { name: 'portraits/mine' }).click();
  await expect(workflow).toHaveValue('portraits/mine');
  await workflow.click();
  await expect(list.getByRole('option').first()).not.toHaveText('portraits/mine');  // ours are still there, to go back to
  await expect(list.getByText('Custom', { exact: true })).toBeVisible();
  await page.keyboard.press('Escape');  // closes the list, not the window
  await expect(list.getByText('Custom', { exact: true })).toHaveCount(0);
  await more.getByRole('button', { name: 'Done' }).click();
  await expect(task(page).getByLabel('Prompt', { exact: true })).toHaveValue('a quiet harbour');
  await expect(task(page).getByText(/new jobs?/)).toBeVisible();
  await task(page).getByRole('button', { name: /^Queue/ }).first().click();
  await expect.poll(async () => (await waiting(request)).length).toBeGreaterThan(0);
  await request.delete('/api/canvas/workflow?path=portraits/mine');
});
