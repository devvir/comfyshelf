// The status bar along the bottom (features/shell/StatusBar.tsx), and the logs it opens in the panel above it.
import { expect, test } from './fixtures';

test('the status bar is on every tab; the logs open above it, resize from their top edge, and keep their height', async ({ page }) => {
  await page.goto('/');
  const bar = page.getByRole('contentinfo', { name: 'Status' });
  await expect(bar.getByRole('button', { name: /Queue empty|running|waiting|Engine offline/ })).toBeVisible();
  await expect(bar.getByLabel('Disks')).toBeVisible();
  for (const tab of ['Gallery', 'Queue', 'Canvas']) {
    await page.getByRole('tab', { name: tab }).click();
    await expect(bar).toBeVisible();
  }
  const top = (await bar.boundingBox())!.y;

  // the library log: over the page, above the bar (the bar does not move)
  await bar.getByRole('button', { name: 'Library log' }).click();
  const logs = page.getByRole('region', { name: 'Logs' });
  await expect(logs).toBeVisible();
  await expect(logs.getByText(/No scan or move has run|scan/).first()).toBeVisible();
  expect((await bar.boundingBox())!.y).toBe(top);
  const vh = page.viewportSize()!.height, h0 = (await logs.boundingBox())!.height;
  expect(Math.abs(h0 - vh * .5)).toBeLessThan(vh * .08);  // half the window, the first time

  // the engine log, in the same panel (root sees it)
  await logs.locator('label', { hasText: 'Engine log' }).click();
  await expect(bar.getByRole('button', { name: 'Engine log' })).toHaveAttribute('aria-pressed', 'true');

  // dragged up from its top edge: taller, and as tall after a reload
  const edge = logs.getByRole('separator');
  const e = (await edge.boundingBox())!;
  await page.mouse.move(e.x + e.width / 2, e.y + e.height / 2);
  await page.mouse.down();
  await page.mouse.move(e.x + e.width / 2, e.y + e.height / 2 - 120, { steps: 6 });
  await page.mouse.up();
  const h1 = (await logs.boundingBox())!.height;
  expect(h1).toBeGreaterThan(h0 + 80);
  await logs.getByRole('button', { name: 'Close' }).click();
  await expect(logs).toBeHidden();
  await page.reload();
  await bar.getByRole('button', { name: 'Library log' }).click();
  await expect.poll(async () => Math.round((await logs.boundingBox())?.height ?? 0)).toBeGreaterThan(h0 + 70);
  // Esc closes it, and the button opens and closes it
  await page.keyboard.press('Escape');
  await expect(logs).toBeHidden();
  await bar.getByRole('button', { name: 'Library log' }).click();
  await expect(logs).toBeVisible();
  await bar.getByRole('button', { name: 'Library log' }).click();
  await expect(logs).toBeHidden();
});

test('the queue in the status bar opens the Queue', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('contentinfo', { name: 'Status' }).getByRole('button', { name: /Queue empty|running|waiting|Engine offline/ }).click();
  await expect(page.getByRole('tab', { name: 'Queue' })).toHaveAttribute('aria-selected', 'true');
});

test('the disks: one gauge for the fullest disk, every disk on hover', async ({ page, request }) => {
  const disks = await (await request.get('/api/machine/disks')).json();
  expect(disks.length).toBeGreaterThan(0);
  await page.goto('/');
  const gauge = page.getByRole('contentinfo', { name: 'Status' }).getByLabel('Disks');
  await gauge.hover();
  for (const d of disks) await expect(page.getByRole('tooltip')).toContainText(d.holds.join(', '));
});

test.describe('on a phone', () => {
  test.use({ viewport: { width: 390, height: 800 }, hasTouch: true });

  test('the status is one line above the tabs; a tap opens the status page, with the logs beside it', async ({ page }) => {
    await page.goto('/');
    const line = page.getByRole('button', { name: 'Status' });
    await expect(line).toContainText(/Queue empty|running|waiting|Engine offline/);
    await line.click();
    const sheet = page.getByRole('region', { name: 'Status' });
    await expect(sheet.getByLabel('Disks')).toBeVisible();
    await expect(sheet.getByRole('button', { name: 'Library log' })).toHaveCount(0);  // the logs are its pages, not buttons on it
    await sheet.locator('label', { hasText: 'Library log' }).click();
    await expect(sheet.getByText(/No scan or move has run|scan/).first()).toBeVisible();
    await line.click();
    await expect(sheet).toBeHidden();
  });
});

test('the live preview opens and closes from its place in the status bar, which never moves', async ({ page }) => {
  await page.goto('/');
  const anchor = page.getByRole('contentinfo', { name: 'Status' }).getByRole('button', { name: /Preview/ });
  const pv = page.getByLabel('Live preview');
  if (await pv.isVisible()) await anchor.click();
  await expect(pv).toBeHidden();
  const at = await anchor.boundingBox();
  await anchor.click();
  await expect(pv).toBeVisible();
  await expect(anchor).toHaveAttribute('aria-pressed', 'true');
  expect(await anchor.boundingBox()).toEqual(at);
  await expect(page.getByTitle('Show the live preview').and(page.locator(':not([data-preview-anchor])'))).toHaveCount(0);  // no pill of its own
  await anchor.click();
  await expect(pv).toBeHidden();
  expect(await anchor.boundingBox()).toEqual(at);
});
