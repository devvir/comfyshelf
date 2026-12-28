// The page without a connection (public/sw-offline.js, app/offline.ts): what was read stays readable.
import { expect, test } from './fixtures';

test.use({ serviceWorkers: 'allow' });

test('a gallery that was open opens again with no connection, and says the device is offline', async ({ page, context }) => {
  await page.goto('/');
  const card = page.locator('[data-i]').first();
  await expect(card).toBeVisible();
  await page.evaluate(() => navigator.serviceWorker.ready.then(() => undefined));
  await page.reload();  // (the first visit installs the worker; from the second, it keeps what the page reads)
  await expect(card).toBeVisible();
  await expect.poll(() => page.evaluate(async () => (await (await caches.open('comfyshelf-answers')).keys()).length)).toBeGreaterThan(2);
  // (the page's code is kept as it is read, file by file on the development server: until all of it is)
  const code = () => page.evaluate(async () => (await (await caches.open('comfyshelf-page')).keys()).length);
  let was = -1;
  await expect.poll(async () => { const n = await code(), same = n === was && n > 0; was = n; return same; }, { intervals: [1000], timeout: 30_000 }).toBe(true);

  await context.setOffline(true);
  await page.reload();
  await expect(page.getByRole('tab', { name: 'Gallery' })).toBeVisible();
  await expect(card).toBeVisible();                                           // the list, as it was last read
  await expect(page.getByRole('status').filter({ hasText: 'This device is offline' })).toBeVisible();

  await context.setOffline(false);                                            // back: the notice goes, and nothing kept is shown as new
  await expect(page.getByRole('status').filter({ hasText: 'offline' })).toBeHidden({ timeout: 20_000 });
});

test('what the worker kept is for one user: told of another, it is thrown away', async ({ page }) => {
  await page.goto('/');
  await expect(page.locator('[data-i]').first()).toBeVisible();
  await page.evaluate(() => navigator.serviceWorker.ready.then(() => undefined));
  await page.reload();
  const kept = () => page.evaluate(async () => (await (await caches.open('comfyshelf-answers')).keys()).map(k => new URL(k.url).pathname));
  await expect.poll(async () => (await kept()).some(p => p.startsWith('/api/images'))).toBe(true);
  // (the page goes on asking, and what it reads from then on is the new one's: an answer put there by hand says what went)
  await page.evaluate(async () => { await (await caches.open('comfyshelf-answers')).put('/api/of-the-one-before', new Response('{}')); });
  await page.evaluate(() => navigator.serviceWorker.ready.then(r => r.active!.postMessage({ keptFor: '99.99' })));
  await expect.poll(async () => (await kept()).includes('/api/of-the-one-before')).toBe(false);
  expect(await page.evaluate(async () => (await (await caches.open('comfyshelf-answers')).match('/__kept-for'))?.text())).toBe('99.99');
});
