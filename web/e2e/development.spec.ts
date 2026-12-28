// The page as `./shelf dev` serves it: file by file, each reloaded when it changes. What can stop it there does not show in
// the page as it is built (which the other tests run on, in CI), and leaves an empty page. So it is opened once here.
import { spawn } from 'node:child_process';
import { expect, test } from './fixtures';

const slot = Number(process.env.PW_SLOT || 0), PORT = 8900 + slot;

test('the development page starts', async ({ page }) => {
  test.setTimeout(120_000);
  const vite = spawn('npx', ['vite', '--port', String(PORT), '--strictPort'], { detached: true, stdio: 'ignore',
    env: { ...process.env, API_URL: `http://127.0.0.1:${8774 + 2 * slot}`, VITE_CACHE: `node_modules/.vite-development-${slot}` } });
  try {
    const wrong: string[] = [];
    page.on('pageerror', e => wrong.push(e.message));
    page.on('console', m => { if (m.type() === 'error' && /same key|preamble/.test(m.text())) wrong.push(m.text()); });
    await expect.poll(() => fetch(`http://127.0.0.1:${PORT}/`).then(r => r.ok, () => false), { timeout: 60_000 }).toBe(true);
    await page.goto(`http://127.0.0.1:${PORT}/`);
    await expect(page.getByRole('tab', { name: 'Gallery' })).toBeVisible({ timeout: 60_000 });
    expect(wrong).toEqual([]);
  } finally { process.kill(-vite.pid!); }
});

test('until the page\'s code has run, the page says it is starting: never blank', async ({ request }) => {
  const html = await (await request.get('/')).text();
  expect(html).toMatch(/<div id="root"><div [^>]*><img [^>]*icon-192[^>]*><p [^>]*>Starting ComfyShelf…<\/p><\/div><\/div>/);  // its mark, and what it is doing
});

test('the page\'s code cannot be fetched: the page says the server is not reachable and tries again, until it is', async ({ page }) => {
  let down = true, asked = 0;
  await page.route(/\/(src\/main\.tsx|assets\/index-[^/]+\.js)(\?.*)?$/, r => { asked++; return down ? r.abort() : r.continue(); });
  await page.goto('/');
  await expect(page.getByText('ComfyShelf is not reachable. Trying again…')).toBeVisible();
  await expect(page.getByText('Starting ComfyShelf…')).toHaveCount(0);
  expect(await page.evaluate(() => getComputedStyle(document.body).margin)).toBe('0px');  // and no white edge around it
  await expect.poll(() => asked, { timeout: 15_000 }).toBeGreaterThan(1);  // asked again by itself
  down = false;
  await expect(page.getByRole('tab', { name: 'Gallery' })).toBeVisible({ timeout: 30_000 });
});
