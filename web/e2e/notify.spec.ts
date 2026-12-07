// The app on this device: installable (its manifest, its service worker), a notification's place opened from the
// address, and Settings > App and notifications: what each user is told about.
import { expect, test } from '@playwright/test';

test('installable: the manifest and the service worker', async ({ page, request }) => {
  const m = await (await request.get('/manifest.webmanifest')).json();
  expect(m.name).toBe('ComfyShelf');
  expect(m.display).toBe('standalone');
  for (const i of m.icons) expect((await request.get(i.src)).ok()).toBeTruthy();
  await page.goto('/');
  await expect.poll(() => page.evaluate(async () => !!(await navigator.serviceWorker.getRegistration())?.active)).toBe(true);
});

test("a notification's place: the address opens that tab, then reads plain again", async ({ page }) => {
  await page.goto('/?tab=queue');
  await expect(page.getByRole('tab', { name: /Queue/ })).toHaveAttribute('aria-selected', 'true');
  await expect(page).toHaveURL(/\/$/);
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
  await each.click();
  await expect(each).toBeChecked();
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
});
