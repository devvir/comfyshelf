// The page without a connection (loaded by sw.js). What was read stays readable: the page's own code, and what the
// server last answered to the page's questions (the gallery's lists, a picture's details). The network is always
// asked first, so nothing here is ever shown in place of a fresh answer: what is kept is only what is given when the
// network gives nothing.
//
// Pictures, videos and thumbnails are not kept here. The server names each with its version and lets the browser
// keep it for good, so the browser's own cache already has every one that was shown.
//
// What the server answered belongs to whoever asked. The page says who it is for (FOR), and what was kept for
// somebody else, or before a sign-out, is thrown away.
const SHELL = 'comfyshelf-page', DATA = 'comfyshelf-answers', OWNER = '/__kept-for';
const MOST = { [SHELL]: 2500, [DATA]: 400 };  // entries kept in each (the oldest go first)
const SLOW = 4000;  // ms a page's opening waits for the network before what was kept is shown instead
const LARGE = 2 * 1024 * 1024;  // an answer larger than this is not kept

/** What is done with a request: 'page' (the page and its code), 'answer' (what the server said), or nothing (left to
 *  the browser: changes, streams, files, other sites). */
function kindOf(method, url, origin, headers) {
  if (method !== 'GET' || url.origin !== origin || headers.has('range')) return null;
  if ((headers.get('accept') || '').includes('text/event-stream')) return null;
  const p = url.pathname;
  if (!p.startsWith('/api/')) return p.startsWith('/__vite_ping') ? null : 'page';
  if (p === '/api/access' || p.startsWith('/api/events')) return null;  // who is signed in is never answered from memory here (the page keeps its own last word, and says it is away)
  if (/\/(file|thumb|frame|preview|small|download)\b/.test(p) || url.searchParams.has('v')) return null;  // files: the browser's own cache
  return 'answer';
}

async function keep(name, request, response) {
  const c = await caches.open(name);
  await c.put(request, response);
  const keys = await c.keys();
  for (const k of keys.slice(0, Math.max(0, keys.length - MOST[name]))) await c.delete(k);
}

const kept = async (name, request) => (await caches.open(name)).match(request, { ignoreVary: true });

async function page(event) {
  const { request } = event, opening = request.mode === 'navigate';
  const asked = fetch(request).then(r => {
    if (r.ok && r.type === 'basic') event.waitUntil(keep(SHELL, request, r.clone()));
    return r;
  });
  if (!opening) return asked.catch(async e => (await kept(SHELL, request)) || Promise.reject(e));
  // the page itself: a network that neither answers nor fails is not waited for, when there is a page to show
  const slow = new Promise(done => setTimeout(done, SLOW, null));
  const first = await Promise.race([asked.catch(() => null), slow]);
  return first || (await kept(SHELL, request)) || (await kept(SHELL, new Request('/'))) || asked;
}

async function answer(event) {
  const { request } = event;
  try {
    const r = await fetch(request);
    const small = Number(r.headers.get('content-length') || 0) <= LARGE;
    const json = (r.headers.get('content-type') || '').includes('application/json');
    if (r.ok && json && small && !/no-store/.test(r.headers.get('cache-control') || '')) event.waitUntil(keep(DATA, request, r.clone()));
    return r;
  } catch (e) {
    const was = await kept(DATA, request);
    if (!was) throw e;
    const h = new Headers(was.headers);
    h.set('X-ComfyShelf-Kept', '1');  // (said to whoever reads it: this is what was answered before, not now)
    return new Response(was.body, { status: was.status, statusText: was.statusText, headers: h });
  }
}

/** Who the answers are kept for: another one, or nobody (signed out), and they are thrown away. */
async function keptFor(who) {
  const c = await caches.open(DATA), was = await c.match(OWNER);
  if ((was ? await was.text() : null) === who) return;
  await caches.delete(DATA);
  if (who) await (await caches.open(DATA)).put(OWNER, new Response(who));
}

if (typeof self !== 'undefined' && self.addEventListener) {
  self.addEventListener('fetch', event => {
    const kind = kindOf(event.request.method, new URL(event.request.url), self.location.origin, event.request.headers);
    if (kind === 'page') event.respondWith(page(event));
    else if (kind === 'answer') event.respondWith(answer(event));
  });
  self.addEventListener('message', event => {
    if (event.data && 'keptFor' in event.data) event.waitUntil(keptFor(event.data.keptFor));
  });
}
if (typeof module !== 'undefined') module.exports = { kindOf };
