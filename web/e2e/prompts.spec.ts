// Library > Prompts: picking prompts to name them.
import { expect, test } from './fixtures';

test('prompts are picked as in any list: Shift+click a range, Select all, and named together', async ({ page }) => {
  await page.goto('/#tab=tools&tool=prompts');
  const boxes = page.getByRole('checkbox', { name: /^Select #/ });
  await expect(boxes.first()).toBeVisible();
  expect(await boxes.count()).toBeGreaterThan(1);
  const picked = page.getByText(/^\d+ selected$/);
  await boxes.nth(0).click();
  await boxes.nth(1).click({ modifiers: ['Shift'] });  // from the last clicked to this one
  await expect(picked).toHaveText('2 selected');
  await boxes.nth(1).click();  // one off
  await expect(picked).toHaveText('1 selected');
  await boxes.nth(0).click({ modifiers: ['Shift'] });  // off, from the last clicked to this one
  await expect(picked).toHaveText('0 selected');
  await page.getByRole('checkbox', { name: 'Select all in this list' }).first().click();  // a list's own: its header
  await expect(boxes.nth(0)).toBeChecked(); await expect(boxes.nth(1)).toBeChecked();
  await page.getByRole('checkbox', { name: 'Select all in this list' }).first().click();
  await expect(picked).toHaveText('0 selected');
  await page.getByRole('button', { name: 'Select all' }).click();
  await expect(picked).toHaveText(/^\d+ selected$/);
  await expect(page.getByRole('button', { name: 'Select none' })).toBeVisible();
  await page.getByRole('button', { name: 'Select none' }).click();
  await expect(picked).toHaveText('0 selected');
  await expect(page.getByLabel('New name for the selected prompts').first()).toHaveAttribute('placeholder', 'New name');
});

test('the selected prompts rewritten together, read, corrected and kept for the prompt helper to learn from', async ({ page, request }) => {
  const all = async () => { const q = await (await request.get('/api/queue')).json(); return [...q.running.map((j: { id: string }) => j.id), ...(await (await request.get('/api/queue/ids')).json()).ids]; };
  await request.post('/api/queue/cancel', { data: { ids: await all() } });
  await request.put('/api/queue/paused', { data: { paused: false } });
  await request.post('/api/test/engine?paused=false&seconds=0.2');
  try {
    await page.goto('/#tab=tools&tool=prompts');
    const boxes = page.getByRole('checkbox', { name: /^Select #/ });
    await boxes.nth(0).click();
    await boxes.nth(1).click();
    await page.getByRole('button', { name: 'Rewrite...' }).click();
    const win = page.getByRole('dialog', { name: /Rewrite prompts/ });
    await expect(win.getByText('2 prompts')).toBeVisible();
    await win.getByLabel('Style').click();
    await page.getByRole('option', { name: 'Tags' }).click();
    await win.getByRole('button', { name: 'Rewrite', exact: true }).click();
    const results = win.getByRole('textbox', { name: /^Rewritten: / });
    await expect(results).toHaveCount(2, { timeout: 20_000 });
    await expect(results.first()).toHaveValue(/^Rewritten: /);
    await results.first().fill('photo, a corrected prompt');
    await win.getByRole('button', { name: 'Keep all' }).click();
    await expect(win.getByRole('button', { name: 'Kept' })).toBeDisabled();
    expect((await (await request.get('/api/prompting')).json()).learned).toBeGreaterThanOrEqual(2);
  } finally {
    await request.post('/api/test/engine?paused=true');
  }
});
