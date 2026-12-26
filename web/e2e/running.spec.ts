// The running jobs at the top of the Queue: a line each that fills as the job goes on, opened for the rest.
import { expect, test } from './fixtures';

const JOB = { id: 'run-1', state: 'running', ours: true, source: 'ComfyShelf', task: 'Image to video', why: 'Run on this card', card: 'Card A', card_id: 'gpu0', prompt_alias: 'school/casual',
  positive: 'She walks', model: 'some-model', steps: 8, stage: 'Sampling', elapsed: 2040, left: 240, progress: { value: 6, max: 8 } };

for (const phone of [true, false]) test(`a running job is one line that fills as it goes on: ${phone ? 'closed on a phone' : 'open on a computer'}, and kept as it was left`, async ({ page }) => {
  if (phone) await page.setViewportSize({ width: 390, height: 800 });
  await page.route(/\/api\/queue(\?|$)/, async r => { const a = await r.fetch(); await r.fulfill({ response: a, json: { ...await a.json(), running: [JOB] } }); });
  await page.goto('/#tab=queue');
  const run = page.locator('[data-run]'), line = run.getByRole('button', { name: /details$/ }), cancel = run.getByRole('button', { name: 'Cancel' });
  await expect(run.getByRole('progressbar')).toHaveAttribute('aria-valuenow', '75');
  await expect(run.getByText('6/8')).toBeVisible();
  const tall = async () => (await run.boundingBox())!.height;
  if (phone) {
    await expect(line).toHaveAttribute('aria-expanded', 'false');
    expect(await tall()).toBeLessThan(44);
    await expect(run.getByRole('img', { name: 'Run on this card' })).toBeVisible();  // why, as an icon; the card's name is with the rest
    await expect(cancel).toHaveCount(0);  // closed: nothing in it can be reached
  } else await expect(cancel).toBeVisible();
  await line.click();
  if (phone) { await expect(cancel).toBeVisible(); await expect(run.locator('[data-card]')).toHaveText('Card A'); }
  else await expect(cancel).toHaveCount(0);
  await page.reload();
  await expect(line).toHaveAttribute('aria-expanded', String(phone));  // as it was left
  await page.unrouteAll({ behavior: 'ignoreErrors' });  // (a read may be under way as the test ends)
});

test("on a phone, the status page's meters fit: none is cut off at the side", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 800 });
  await page.goto('/#tab=queue');
  await page.getByRole('button', { name: 'Status' }).click();
  const meters = page.locator('[data-page] [role=meter]');
  await expect(meters.first()).toBeVisible();
  for (const m of await meters.all()) { const b = (await m.boundingBox())!; expect(b.x + b.width).toBeLessThanOrEqual(390); }
});
