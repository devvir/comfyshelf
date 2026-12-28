// The Queue tab: what a user does to waiting jobs (move, filter, sort, open, cancel, remove duplicates), the
// finished list, and what the tab says when there is nothing to show. Jobs are queued through the API from a demo image.
import { expect, test, type APIRequestContext, type Page } from './fixtures';

test.beforeEach(async ({ page, request }) => {
  page.on('dialog', d => { throw new Error(`native ${d.type()} dialog: ${d.message()}`); });
  page.on('pageerror', e => { throw e; });
  await request.put('/api/queue/paused', { data: { paused: true } });  // every job waits: none is handed to the engine
});
test.afterEach(async ({ request }) => {
  const ids = (await (await request.get('/api/queue/ids')).json()).ids;
  if (ids.length) await request.post('/api/queue/cancel', { data: { ids } });
  await request.put('/api/queue/paused', { data: { paused: false } });
});

const rows = (page: Page) => page.locator('tr[data-job]');
const bar = (page: Page) => page.getByRole('toolbar', { name: 'Selection' });
const menu = (page: Page) => page.getByRole('menu').first();

/** Jobs queued from the first demo image with metadata, one per seed, in this order. */
async function queue(request: APIRequestContext, seeds: string): Promise<string[]> {
  const it = (await (await request.get('/api/images', { params: { limit: 1, meta: 'with' } })).json()).items[0];
  const r = await request.post('/api/gen/submit', { data: { image_id: it.id, seed_mode: 'list', seed_spec: seeds } });
  expect(r.ok(), await r.text()).toBe(true);
  return (await r.json()).prompt_ids;
}
async function open(page: Page) {
  await page.goto('/#tab=queue');
  await expect(page.getByRole('tab', { name: /^Queue/ })).toHaveAttribute('aria-selected', 'true');
}
/** The seeds of the waiting jobs, as listed. */
const seeds = (page: Page) => rows(page).evaluateAll(trs => trs.map(tr => [...tr.querySelectorAll('td')].map(td => td.textContent?.trim()).find(t => /^4\d{4}$/.test(t ?? ''))));

test('an empty queue says so, and so does a filter nothing matches', async ({ page, request }) => {
  await open(page);
  await expect(page.getByText('The queue is empty.')).toBeVisible();
  await expect(page.getByText('No job is running.')).toBeVisible();
  await expect(page.locator('[data-count]')).toHaveText('0 of 0');
  await queue(request, '41001-41003');
  await expect(rows(page)).toHaveCount(3);  // told by the server: no reload
  await expect(page.locator('[data-count]')).toHaveText('1–3 of 3');
  const filter = page.getByPlaceholder('Filter: text, seed or #hash');
  await filter.fill('41002');
  await expect(rows(page)).toHaveCount(1);
  await expect(page.getByText('2 hidden by the filter')).toBeVisible();
  await expect(page.locator('[data-count]')).toHaveText('1–1 of 1');
  await filter.fill('no job has these words');
  await expect(page.getByText('No jobs match the filter.')).toBeVisible();
  await filter.fill('');
  await expect(rows(page)).toHaveCount(3);
});

test('jobs moved with the selection bar: Top, Up, Down and Bottom; Alt and the arrows do the same', async ({ page, request }) => {
  await queue(request, '42001-42004');
  await open(page);
  await expect.poll(() => seeds(page)).toEqual(['42001', '42002', '42003', '42004']);
  await rows(page).nth(3).click();
  await expect(bar(page).getByText('1 selected')).toBeVisible();
  await bar(page).getByRole('button', { name: 'Top' }).click();
  await expect.poll(() => seeds(page)).toEqual(['42004', '42001', '42002', '42003']);
  await bar(page).getByRole('button', { name: 'Down' }).click();
  await expect.poll(() => seeds(page)).toEqual(['42001', '42004', '42002', '42003']);
  await bar(page).getByRole('button', { name: 'Bottom' }).click();
  await expect.poll(() => seeds(page)).toEqual(['42001', '42002', '42003', '42004']);
  await bar(page).getByRole('button', { name: 'Up' }).click();
  await expect.poll(() => seeds(page)).toEqual(['42001', '42002', '42004', '42003']);
  await page.keyboard.press('Alt+ArrowUp');
  await expect.poll(() => seeds(page)).toEqual(['42001', '42004', '42002', '42003']);
  await page.keyboard.press('Alt+ArrowDown');
  await expect.poll(() => seeds(page)).toEqual(['42001', '42002', '42004', '42003']);
  // the order is the server's, not only the page's
  await page.reload();
  await expect.poll(() => seeds(page)).toEqual(['42001', '42002', '42004', '42003']);
});

test("a job's menu: Move to top and Move to bottom, and the menu of several says how many", async ({ page, request }) => {
  await queue(request, '43001-43003');
  await open(page);
  await expect.poll(() => seeds(page)).toEqual(['43001', '43002', '43003']);
  await rows(page).nth(2).click({ button: 'right' });
  await menu(page).getByRole('menuitem', { name: 'Move to top' }).click();
  await expect.poll(() => seeds(page)).toEqual(['43003', '43001', '43002']);
  await rows(page).first().click({ button: 'right' });
  await menu(page).getByRole('menuitem', { name: 'Move to bottom' }).click();
  await expect.poll(() => seeds(page)).toEqual(['43001', '43002', '43003']);
  await rows(page).first().click();
  await rows(page).nth(1).click({ modifiers: ['Control'] });
  await rows(page).nth(1).click({ button: 'right' });
  await expect(menu(page).getByRole('menuitem', { name: 'New task for 2 jobs...' })).toBeVisible();
  await expect(menu(page).getByRole('menuitem', { name: 'Cancel 2 jobs' })).toBeVisible();
  await page.keyboard.press('Escape');
});

test('a column header sorts the list, then the other way, then back to the queue order', async ({ page, request }) => {
  await queue(request, '44003,44001,44002');
  await open(page);
  await expect.poll(() => seeds(page)).toEqual(['44003', '44001', '44002']);
  const head = page.locator('th', { hasText: /^Seed/ });
  await head.click();
  await expect(head).toHaveText('Seed ▴');
  await expect.poll(() => seeds(page)).toEqual(['44001', '44002', '44003']);
  await head.click();
  await expect(head).toHaveText('Seed ▾');
  await expect.poll(() => seeds(page)).toEqual(['44003', '44002', '44001']);
  await head.click();
  await expect(head).toHaveText('Seed');
  await expect.poll(() => seeds(page)).toEqual(['44003', '44001', '44002']);
});

test('cancelling: Delete asks first, Keep keeps the jobs; Esc clears the selection; the bar cancels several', async ({ page, request }) => {
  await queue(request, '45001-45003');
  await open(page);
  await expect(rows(page)).toHaveCount(3);
  await rows(page).first().click();
  await page.keyboard.press('Delete');
  const ask = page.getByRole('dialog', { name: 'Cancel 1 job?' });
  await expect(ask.getByText('The job will be removed from the queue.')).toBeVisible();
  await ask.getByRole('button', { name: 'Keep' }).click();
  await expect(ask).toBeHidden();
  await expect(rows(page)).toHaveCount(3);
  await page.keyboard.press('Escape');
  await expect(bar(page)).toHaveCount(0);
  await page.keyboard.press('Control+a');
  await expect(bar(page).getByText('3 selected')).toBeVisible();
  await bar(page).getByRole('button', { name: 'Cancel' }).click();
  const all = page.getByRole('dialog', { name: 'Cancel 3 jobs?' });
  await expect(all.getByText('The 3 jobs will be removed from the queue.')).toBeVisible();
  await all.getByRole('button', { name: 'Cancel 3 jobs' }).click();
  await expect(page.getByText('3 jobs cancelled.')).toBeVisible({ timeout: 15_000 });  // a toast: shown once the server answers
  await expect(page.getByText('The queue is empty.')).toBeVisible();
});

test("a job's details open under its row; a double click opens New task for that job", async ({ page, request }) => {
  await queue(request, '46001-46002');
  await open(page);
  await expect(rows(page)).toHaveCount(2);
  await rows(page).first().getByRole('button', { name: 'Details' }).click();
  const det = page.locator('tr + tr').filter({ hasNot: page.locator('[data-job]') }).first();
  await expect(det).toBeVisible();
  await rows(page).first().getByRole('button', { name: 'Details' }).click();
  await expect(page.locator('tbody tr:not([data-job])')).toHaveCount(0);
  await rows(page).nth(1).dblclick();
  const task = page.getByRole('dialog', { name: /New task/ });
  await expect(task).toBeVisible();
  await expect(task.getByRole('radiogroup', { name: 'Seeds' })).toBeVisible();  // the window read and drawn (its Queue button's name follows the plan)
});

test('duplicates: jobs that repeat one ahead are counted, explained and removed together', async ({ page, request }) => {
  // New task never queues a job twice; the canvas runs a workflow as often as it is asked
  const it = (await (await request.get('/api/images', { params: { limit: 1, meta: 'with' } })).json()).items[0];
  const workflow = await (await request.get(`/api/canvas/image/${it.id}`)).json();
  for (let k = 0; k < 3; k++) expect((await request.post('/api/canvas/run', { data: { workflow } })).ok()).toBe(true);
  await queue(request, '47001');  // one of its own
  await open(page);
  await expect(rows(page)).toHaveCount(4);
  await expect(rows(page).getByText('repeat', { exact: true })).toHaveCount(2);
  await page.getByRole('button', { name: 'Remove 2 duplicates' }).click();
  const ask = page.getByRole('dialog', { name: 'Remove 2 duplicate jobs?' });
  await expect(ask.getByText('2 jobs repeat a job ahead in the queue.')).toBeVisible();
  await ask.getByRole('button', { name: 'Remove' }).click();
  await expect(page.getByText('2 duplicate jobs removed.')).toBeVisible();
  await expect(rows(page)).toHaveCount(2);
  await expect(page.getByRole('button', { name: /^Remove \d+ duplicate/ })).toHaveCount(0);
});

test('a finished job is listed under Finished with its mark; Clear empties the list', async ({ page, request }) => {
  await request.post('/api/test/engine?paused=false&seconds=0.1');
  await request.put('/api/queue/paused', { data: { paused: false } });
  await queue(request, '48001');
  await open(page);
  const finished = page.locator('table').filter({ has: page.locator('th', { hasText: 'Took' }) });
  await expect(finished.locator('tbody tr').filter({ hasText: '48001' })).toBeVisible({ timeout: 30_000 });
  await expect(finished.locator('tbody tr').filter({ hasText: '48001' }).getByText('✓')).toBeVisible();
  await page.getByRole('button', { name: 'Clear', exact: true }).click();
  await expect(page.getByText('Finished', { exact: true })).toHaveCount(0);
  await page.reload();
  await expect(page.getByText('The queue is empty.')).toBeVisible();
  await expect(page.getByText('Finished', { exact: true })).toHaveCount(0);  // kept cleared
  await request.post('/api/test/unmake');
});

test('a job that ends after the page read the queue, before its event stream is open, does not stay as running', async ({ browser, request }) => {
  const ctx = await browser.newContext({ serviceWorkers: 'block' }), page = await ctx.newPage();
  try {
    await request.post('/api/test/engine?paused=true');
    await request.put('/api/queue/paused', { data: { paused: false } });
    await queue(request, '48101');
    await expect.poll(async () => (await (await request.get('/api/comfy/status')).json()).running_ids?.length).toBe(1);
    let go!: () => void;
    const held = new Promise<void>(r => { go = r; });
    await page.route(/\/api\/events/, async r => { await held; await r.continue(); });
    // until then the queue is as the page first read it (without the stream it is read again every few seconds)
    let open_ = false;
    const first = new Map<string, string>();
    await page.route(/\/api\/queue(\?|\/finished|\/totals|$)/, async r => {
      if (open_ || r.request().method() !== 'GET') return r.continue();
      const url = r.request().url();
      if (!first.has(url)) first.set(url, await (await r.fetch()).text());
      await r.fulfill({ contentType: 'application/json', body: first.get(url)! });
    });
    await open(page);
    const running = page.getByText(/seed 48101/).first();
    await expect(running).toBeVisible();  // running, as the page read it
    await request.post('/api/test/engine?paused=false&seconds=0.1');
    await expect.poll(async () => (await (await request.get('/api/comfy/status')).json()).running_ids?.length, { timeout: 20_000 }).toBe(0);
    const opened = page.waitForResponse(/\/api\/events/);
    go();
    await opened;
    open_ = true;
    await expect(page.locator('table').filter({ has: page.locator('th', { hasText: 'Took' }) }).locator('tbody tr').filter({ hasText: '48101' })).toBeVisible();
    await expect(page.getByText('The queue is empty.')).toBeVisible();
    await expect(running).toHaveCount(0);
  } finally {
    await ctx.close();
    await request.post('/api/test/unmake');
  }
});

test('Pause and Resume: the queue says it is paused, and jobs wait until it is resumed', async ({ page, request }) => {
  await queue(request, '49001');
  await open(page);
  await expect(page.getByText('paused', { exact: true })).toBeVisible();  // paused by the test
  await expect(page.getByRole('button', { name: 'Stop' })).toBeDisabled();  // nothing running
  await page.getByRole('button', { name: 'Resume' }).click();
  await expect(page.getByText('paused', { exact: true })).toHaveCount(0);
  await expect(page.getByText('No job is running.')).toHaveCount(0);  // the job is handed to the engine (held there by the stand-in)
  await expect(page.getByRole('button', { name: 'Stop' })).toBeEnabled();
  await page.getByRole('button', { name: 'Stop' }).click();  // stops the job, and pauses
  await expect(page.getByRole('button', { name: 'Resume' })).toBeVisible();
  await expect(page.getByText('No job is running.')).toBeVisible();
  await expect(rows(page)).toHaveCount(1);  // put back in line, not lost
});

test('a row dragged onto another goes before it or after it, by the half it is let go on', async ({ page, request }) => {
  await queue(request, '40101-40103');
  await open(page);
  await expect.poll(() => seeds(page)).toEqual(['40101', '40102', '40103']);
  const r = rows(page);
  const box = async (i: number) => (await r.nth(i).boundingBox())!;
  await r.nth(2).dragTo(r.nth(0), { targetPosition: { x: 40, y: 3 } });  // the top half of the first: before it
  await expect.poll(() => seeds(page)).toEqual(['40103', '40101', '40102']);
  const last = await box(2);
  await r.nth(0).dragTo(r.nth(2), { targetPosition: { x: 40, y: last.height - 3 } });  // the bottom half of the last: after it
  await expect.poll(() => seeds(page)).toEqual(['40101', '40102', '40103']);
  await page.reload();
  await expect.poll(() => seeds(page)).toEqual(['40101', '40102', '40103']);
});

test('a job waiting for a card another program uses says so, and is sent anyway', async ({ page, request }) => {
  await queue(request, '43001');
  const why = 'Another program uses 9 GB of the memory of Card 1. Close that program to run this job.';
  let sent: string[] = [];
  await page.route('**/api/queue?*', async r => {
    const a = await r.fetch(), d = await a.json();
    if (d.pending?.[0] && !sent.length) Object.assign(d.pending[0], { waits: why, anyway: true });
    await r.fulfill({ response: a, json: d });
  });
  await page.route('**/api/queue/anyway', async r => { sent = r.request().postDataJSON().ids; await r.fulfill({ json: { pinned: 1 } }); });
  await open(page);
  const row = page.locator('tr[data-job]').first();
  await expect(row.getByText('Waiting', { exact: true })).toBeVisible();
  await row.getByRole('button', { name: 'Details' }).click();
  await expect(page.getByText(why)).toBeVisible();
  await page.getByRole('button', { name: 'Send anyway' }).click();
  await expect(page.getByText(why)).toHaveCount(0);
  await expect.poll(() => sent.length).toBe(1);
});

test('Select all takes the page; every page is offered, as in the gallery; the bar keeps the few actions and More... opens the rest', async ({ page, request }) => {
  await request.put('/api/queue/paused', { data: { paused: true } });
  try {
    await queue(request, '46001-46104');  // two pages
    await open(page);
    await expect(rows(page)).toHaveCount(100);
    await rows(page).first().click();
    await expect(bar(page).getByText('1 selected')).toBeVisible();
    await bar(page).getByRole('button', { name: 'Select all', exact: true }).click();
    await expect(bar(page).getByText('100 selected')).toBeVisible();
    await expect(bar(page).getByText('All 100 on this page are selected.')).toBeVisible();
    await bar(page).getByRole('button', { name: 'Select all 104' }).click();
    await expect(bar(page).getByText('All 104 selected')).toBeVisible();
    await expect(bar(page).getByText('All 104 jobs are selected.')).toBeVisible();
    await bar(page).getByRole('button', { name: 'Select this page only' }).click();
    await expect(bar(page).getByText('100 selected')).toBeVisible();
    // the keys: the page, then every page
    await page.keyboard.press('Escape');
    await rows(page).first().click();
    await page.keyboard.press('Control+a');
    await expect(bar(page).getByText('100 selected')).toBeVisible();
    await page.keyboard.press('Control+Shift+A');
    await expect(bar(page).getByText('All 104 selected')).toBeVisible();
    // the rest of what can be done is in the jobs' menu
    await expect(bar(page).getByRole('button', { name: 'Attributes...' })).toHaveCount(0);
    await bar(page).getByRole('button', { name: 'More...' }).click();
    const menu = page.getByRole('menu');
    for (const name of ['Move to top', 'Move up', 'Move down', 'Move to bottom', 'New task for 104 jobs...', 'Attributes...', 'Cancel 104 jobs'])
      await expect(menu.getByRole('menuitem', { name, exact: true })).toBeVisible();
    await page.keyboard.press('Escape');
    await bar(page).getByRole('button', { name: 'Cancel' }).click();
    await page.getByRole('dialog', { name: 'Cancel 104 jobs?' }).getByRole('button', { name: 'Cancel 104 jobs' }).click();
    await expect(page.getByText('The queue is empty.')).toBeVisible({ timeout: 20_000 });
  } finally { await request.put('/api/queue/paused', { data: { paused: false } }); }
});
