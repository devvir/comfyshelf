// The app on this device: installable (its manifest, its service worker), a notification's place opened from the
// address, and Settings > App and notifications: what each user is told about.
import { expect, test } from './fixtures';

test('installable: the manifest and the service worker', async ({ page, request }) => {
  const m = await (await request.get('/manifest.webmanifest')).json();
  expect(m.name).toBe('ComfyShelf');
  expect(m.display).toBe('standalone');
  for (const i of m.icons) expect((await request.get(i.src)).ok()).toBeTruthy();
  await page.goto('/');
  await expect.poll(() => page.evaluate(async () => !!(await navigator.serviceWorker.getRegistration())?.active)).toBe(true);
});

test("a notification's place: the address opens that tab, then reads as the tab's own", async ({ page }) => {
  await page.goto('/?tab=queue');
  await expect(page.getByRole('tab', { name: /Queue/ })).toHaveAttribute('aria-selected', 'true');
  await expect(page).toHaveURL(/\/#tab=queue$/);  // the request (?tab=) gone: a reload stays here, Back leaves it
});

test('Settings > App and notifications: the events to be told about, kept', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Settings' }).click();
  const settings = page.getByRole('dialog', { name: 'Settings' });
  await settings.getByRole('tab', { name: 'App and notifications' }).click();
  await expect(settings.getByText('Notify me about')).toBeVisible();
  await expect(settings.getByLabel('Notifications on this device')).toBeVisible();  // this machine counts as secure
  const each = settings.getByLabel('Each job done');
  await expect(each).not.toBeChecked();
  const saved = page.waitForResponse(r => r.url().includes('/api/notify/events/') && r.request().method() === 'PUT');
  await each.click();
  await expect(each).toBeChecked();  // at once, before the server answers
  await saved;  // kept: only then is a reload sure to find it
  await page.reload();
  await page.getByRole('button', { name: 'Settings' }).click();
  await settings.getByRole('tab', { name: 'App and notifications' }).click();
  await expect(settings.getByLabel('Each job done')).toBeChecked();
  await settings.getByLabel('Each job done').click();
  await expect(settings.getByLabel('Each job done')).not.toBeChecked();
  await expect(settings.getByLabel('Notifications through push services')).toBeChecked();  // root's switch
});

test('a push arriving while ComfyShelf is on screen: the page shows it', async ({ page, context }) => {
  // A headless browser cannot show system notifications (its permission stays denied), so this covers the push
  // reaching the service worker and the page; the notification itself is checked on a real device.
  await page.goto('/');
  await expect.poll(() => page.evaluate(async () => !!(await navigator.serviceWorker.getRegistration())?.active)).toBe(true);
  const cdp = await context.newCDPSession(page);
  let regId = '';
  cdp.on('ServiceWorker.workerRegistrationUpdated', e => { for (const r of e.registrations) if (!r.isDeleted) regId = r.registrationId; });
  await cdp.send('ServiceWorker.enable');
  await expect.poll(() => regId).not.toBe('');
  await page.bringToFront();
  await cdp.send('ServiceWorker.deliverPushMessage', { origin: new URL(page.url()).origin, registrationId: regId,
    data: JSON.stringify({ title: 'Job done', body: 'a red fox', url: '/?tab=queue', tag: 'job-1', event: 'job_done' }) });
  await expect(page.getByText('Job done: a red fox')).toBeVisible();
  // jobs that count: one toast, counting them, the latest first
  const push = (body: string) => cdp.send('ServiceWorker.deliverPushMessage', { origin: new URL(page.url()).origin, registrationId: regId,
    data: JSON.stringify({ title: 'Job done', body, url: '/?tab=gallery', tag: 'jobs-done', many: '{n} jobs done', event: 'job_done' }) });
  await push('a cat');
  await expect(page.getByText('Job done: a cat')).toBeVisible();
  await push('a dog');
  await expect(page.getByText('2 jobs done: a dog · a cat')).toBeVisible();
  await expect(page.getByText('Job done: a cat')).toHaveCount(0);
});

test('keys and the mouse stay in the app: Back goes to the tab before, never out; Alt+number opens a tab; a setting', async ({ page }) => {
  await page.goto('/');
  const tab = (name: RegExp) => page.locator('#root').getByRole('tab', { name });
  await expect(tab(/Gallery/)).toHaveAttribute('aria-selected', 'true');
  await tab(/Queue/).click();
  await page.keyboard.press('Alt+3');  // the third tab
  const third = page.locator('#root').getByRole('tab').nth(2);
  await expect(third).toHaveAttribute('aria-selected', 'true');
  await page.goBack();  // the browser's Back: the tab before
  await expect(tab(/Queue/)).toHaveAttribute('aria-selected', 'true');
  await page.evaluate(() => document.body.dispatchEvent(new MouseEvent('mouseup', { button: 3, bubbles: true })));  // the mouse's Back button
  await expect(tab(/Gallery/)).toHaveAttribute('aria-selected', 'true');
  await page.keyboard.press('Alt+ArrowLeft');  // the first step: Back goes no further
  await expect(page).toHaveURL(/127\.0\.0\.1/);
  await expect(tab(/Gallery/)).toHaveAttribute('aria-selected', 'true');
  expect(await page.evaluate(() => getComputedStyle(document.documentElement).overscrollBehaviorX)).toBe('none');
  await page.getByRole('button', { name: 'Settings' }).click();
  const settings = page.getByRole('dialog', { name: 'Settings' });
  await settings.getByRole('tab', { name: 'App and notifications' }).click();
  await settings.getByLabel('Keep browser shortcuts inside ComfyShelf').click();  // off: the browser keeps its keys
  await page.keyboard.press('Escape');
  await expect(settings).toBeHidden();
  await page.keyboard.press('Alt+1');
  await expect(tab(/Gallery/)).toHaveAttribute('aria-selected', 'true');
  expect(await page.evaluate(() => getComputedStyle(document.documentElement).overscrollBehaviorX)).not.toBe('none');
});

test('on the canvas, Alt+T opens a new workflow and Alt+W closes it', async ({ page }) => {
  await page.goto('/');
  await page.locator('#root').getByRole('tab', { name: /Gallery/ }).click();
  await page.locator('[data-i]').first().click({ button: 'right' });
  await page.getByRole('menu').getByText('Open in canvas').click();  // a workflow to keep
  const tabs = page.getByRole('tablist', { name: 'Open workflows' }).getByRole('tab');
  await expect(page.locator('.react-flow__node').first()).toBeVisible({ timeout: 15_000 });  // the canvas's first opening reads every node's definition
  const n = await tabs.count();
  await page.locator('.react-flow__pane').click({ position: { x: 5, y: 5 } });
  await page.keyboard.press('Alt+t');
  await expect(tabs).toHaveCount(n + 1);
  await page.keyboard.press('Alt+w');  // the new one is empty: closed without asking
  await expect(tabs).toHaveCount(n);
});
