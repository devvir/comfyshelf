// ComfyShelf's service worker: notifications (Web Push, app/notify.py) and opening the app from one. It caches
// nothing: the page is always what the server has now.
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));

// Safari takes notifications away from a site that receives a push and shows nothing; the others don't when the
// site is on screen.
const strict = /Safari/.test(navigator.userAgent) && !/Chrome|Chromium|Android/.test(navigator.userAgent);

self.addEventListener('push', e => {
  let m = {};
  try { m = e.data ? e.data.json() : {}; } catch { m = { body: e.data && e.data.text() }; }
  e.waitUntil((async () => {
    const wins = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    const open = wins.find(w => w.visibilityState === 'visible' && w.focused);
    if (open && m.event !== 'test' && !strict) { open.postMessage({ notify: m }); return; }  // on screen: the page tells it
    await self.registration.showNotification(m.title || 'ComfyShelf', {
      body: m.body || '', tag: m.tag, icon: '/icons/icon-192.png', badge: '/icons/badge.png', data: { url: m.url || '/' },
    });
  })());
});

self.addEventListener('notificationclick', e => {
  e.notification.close();
  const url = (e.notification.data && e.notification.data.url) || '/';
  e.waitUntil((async () => {
    const wins = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    const w = wins[0];
    if (w) { await w.focus(); w.postMessage({ open: url }); return; }
    await self.clients.openWindow(url);
  })());
});
