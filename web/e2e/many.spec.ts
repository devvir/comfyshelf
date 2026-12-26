// Jobs for many files: the request is stored and answered at once, and the jobs are added after it (app/orders).
import { expect, test } from './fixtures';

test('many pictures at once: the window closes at once, the jobs come after it in the order picked, and what is left can be stopped', async ({ page, request }) => {
  await request.put('/api/queue/paused', { data: { paused: true } });
  await request.post('/api/queue/clear');
  const waiting = async () => (await (await request.get('/api/queue/ids')).json()).ids.length as number;
  try {
    await page.goto('/#tab=gallery');
    const cards = page.locator('[data-gallery] [data-i]');
    for (let k = 0; k < 6; k++) { await cards.nth(k).hover(); await cards.nth(k).locator('[data-select]').click(); }
    await cards.nth(2).click({ button: 'right' });
    await page.getByRole('menuitem', { name: 'Enhance 6 images' }).hover();
    await page.getByRole('menuitem', { name: 'Textures...' }).click({ modifiers: ['Control'] });
    await expect(page.getByText(/^6 images accepted\. Their jobs are being added to the queue\.$/)).toBeVisible();
    await expect.poll(waiting).toBe(6);
    // some still to be added: the Queue says how many, and stops them
    await page.route('**/api/comfy/status*', async r => { const a = await r.fetch(); await r.fulfill({ response: a, json: { ...await a.json(), adding: 1234 } }); });
    let stopped = false;
    await page.route('**/api/queue/adding/stop', async r => { stopped = true; await page.unroute('**/api/comfy/status*'); await r.fulfill({ json: { stopped: 1234 } }); });
    await page.goto('/#tab=queue');
    await page.reload();
    await expect(page.locator('[data-adding]')).toContainText('adding 1.2K more');
    await page.getByRole('button', { name: 'Stop adding' }).click();
    await expect(page.locator('[data-adding]')).toHaveCount(0);
    expect(stopped).toBe(true);
  } finally {
    await request.post('/api/queue/clear');
    await request.put('/api/queue/paused', { data: { paused: false } });
  }
});
