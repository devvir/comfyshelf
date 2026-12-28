// The page without a connection, the page's side (the service worker's: public/sw-offline.js). The worker keeps the
// page's code and what the server last answered. Who is signed in is the one answer it never gives from memory:
// the page keeps its own last word on that here, and says the server is away while it goes by it.
const KEY = 'comfyshelf.access';

/** What the server last said of who this is (signed in, or a ComfyShelf without sign-in). Kept on this device. */
export function keepAccess<T extends { signed_in?: boolean }>(a: T): T {
  try {
    if (a.signed_in) localStorage.setItem(KEY, JSON.stringify(a)); else localStorage.removeItem(KEY);  // signed out: nothing of before
  } catch { /* a browser that keeps nothing: no page without a connection */ }
  return a;
}
export function keptAccess<T>(): T | null {
  try { return JSON.parse(localStorage.getItem(KEY) ?? 'null') as T | null; } catch { return null; }
}

/** The worker is told whose answers it keeps ("user.space"; null: nobody's). For another one, it throws them away. */
export function answersFor(who: string | null): void {
  if (!('serviceWorker' in navigator)) return;
  void navigator.serviceWorker.ready.then(r => r.active?.postMessage({ keptFor: who })).catch(() => {});
}
