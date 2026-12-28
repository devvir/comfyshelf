// ComfyShelf's service worker: notifications (Web Push, app/notify.py) and opening the app from one, and the page
// without a connection (sw-offline.js: what was read stays readable, and the network is always asked first).
importScripts('/sw-offline.js');
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));

// Safari takes notifications away from a site that receives a push and shows nothing; the others don't when the
// site is on screen.
const strict = /Safari/.test(navigator.userAgent) && !/Chrome|Chromium|Android/.test(navigator.userAgent);

// One that counts (many: its title for n, "{n} jobs done"): added to the one of its tag still shown, its latest
// lines listed. Dismissed, the count starts again. The page's toasts group the same way (ui/notify.ts).
const LINES = 4;
function grouped(m, prev) {
  const d = prev && prev.data && prev.data.n ? prev.data : { n: 0, lines: [] };
  const n = d.n + 1, lines = [m.body, ...d.lines].filter(Boolean).slice(0, LINES);
  const more = n - lines.length;
  return { title: n > 1 ? m.many.replace('{n}', n) : m.title, body: lines.join('\n') + (more > 0 ? `\n${more} more` : ''), n, lines };
}

self.addEventListener('push', e => {
  let m = {};
  try { m = e.data ? e.data.json() : {}; } catch { m = { body: e.data && e.data.text() }; }
  e.waitUntil((async () => {
    const wins = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    const open = wins.find(w => w.visibilityState === 'visible' && w.focused);
    if (open && m.event !== 'test' && !strict) { open.postMessage({ notify: m }); return; }  // on screen: the page tells it
    const [prev] = m.many ? await self.registration.getNotifications({ tag: m.tag }) : [];
    const g = m.many ? grouped(m, prev) : { title: m.title, body: m.body || '' };
    await self.registration.showNotification(g.title || 'ComfyShelf', {
      body: g.body, tag: m.tag, icon: '/icons/icon-192.png', badge: '/icons/badge.png', data: { url: m.url || '/', n: g.n, lines: g.lines },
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
