// Talking to ComfyShelf's server, typed from its API description (schema.d.ts, generated: npm run api): a
// path, its parameters, a body and the answer are all checked. A refusal throws, carrying the server's reason.
import createClient from 'openapi-fetch';
import type { paths } from './schema';
import { PAGE_ID } from '../lib/events';

export class ApiError extends Error {
  constructor(message: string, readonly status: number) { super(message); }
}

/** Said in place of a proxy's bare status (502...) or a request that got no answer: ComfyShelf's server is not
 * answering. Why is not known here (the server, the network between, this device's connection), so none is given. */
export const UNREACHABLE = "ComfyShelf's server is not answering.";
/** Called when the server stops answering in the middle of a session: the page then waits for it as it does when it
 * opens (AccessGate), instead of an error for each request that failed meanwhile. */
export const serverDown = new Set<() => void>();
// the web proxy's own answer (an HTML page, not ComfyShelf's JSON): the server behind it is not there
const proxyDown = (r: Response) => [502, 503, 504].includes(r.status) && !(r.headers.get('content-type') ?? '').includes('application/json');

/** Said in place of a bare 408: the request took too long to arrive, which is this device's connection and not the server. */
export const SLOW = 'The connection is too slow. The request did not reach ComfyShelf. Try again.';

const reason = (e: unknown, r: Response): string => {
  if (proxyDown(r)) return UNREACHABLE;
  if (r.status === 408) return SLOW;
  const d = (e as { detail?: unknown } | undefined)?.detail;
  return typeof d === 'string' ? d : d !== undefined ? JSON.stringify(d) : typeof e === 'string' && e ? e : `${r.status} ${r.statusText}`;
};

// The server away for a moment (an update restarts it, a few seconds): what only reads is asked again by itself until
// the server is back, so a list being loaded then arrives a little late instead of failing. The page says the server
// is away at the first try that found it so. Never what changes something (it may have arrived), and not the gate's
// own question, which is what watches for the server.
const AGAIN_MS = [300, 600, 1000, 1500, 2000, 2500];
async function patient(request: Request): Promise<Response> {
  if (request.method !== 'GET' || new URL(request.url).pathname.startsWith('/api/access')) return globalThis.fetch(request);
  for (let i = 0; ; i++) {
    let answer: Response | undefined, failed: unknown;
    try { answer = await globalThis.fetch(request.clone()); }
    catch (e) { if (!(e instanceof TypeError) || request.signal.aborted) throw e; failed = e; }
    if (answer && !proxyDown(answer) && answer.status !== 408) return answer;  // (a reading that arrived too slowly is asked again)
    if (i === 0 && answer?.status !== 408) serverDown.forEach(f => f());
    if (i >= AGAIN_MS.length) { if (answer) return answer; throw failed; }
    await new Promise<void>((done, stop) => {
      const t = setTimeout(done, AGAIN_MS[i]);
      request.signal.addEventListener('abort', () => { clearTimeout(t); stop(request.signal.reason ?? new DOMException('Aborted', 'AbortError')); }, { once: true });
    });
  }
}

// A change just made reaches the server though the page is closed or reloaded at once: the browser drops any other
// request with its page. It keeps 64 KB of them at most, all together, and refuses one past that: only small ones ask.
const KEPT = 2048;
class Kept extends globalThis.Request {
  constructor(input: RequestInfo | URL, init?: RequestInit) {
    const small = init?.body == null || (typeof init.body === 'string' && init.body.length <= KEPT);
    super(input, init?.method && init.method !== 'GET' && small ? { ...init, keepalive: true } : init);
  }
}

export const client = createClient<paths>({ querySerializer: { array: { style: 'form', explode: true } }, fetch: patient, Request: Kept });

// A request made while a query is being read is that query's: dropped with it. A page asks again as its user types,
// sorts or moves on, and only the last answer matters: the query library aborts the read it no longer wants
// (queries.ts: reading), and the server then stops working it out (app/cancellable.py). Set in one place, here, so
// that no query has to pass its own signal along.
let reading: AbortSignal | undefined;
/** `read()` with every request it makes at once tied to `signal`: aborted when the signal is. */
export function during<T>(signal: AbortSignal, read: () => T): T {
  const was = reading;
  reading = signal;
  try { return read(); } finally { reading = was; }
}
for (const method of ['GET', 'POST', 'PUT', 'PATCH', 'DELETE'] as const) {
  const call = client[method] as (path: unknown, init?: Record<string, unknown>) => unknown;
  (client as unknown as Record<string, unknown>)[method] = (path: unknown, init?: Record<string, unknown>) => call(path, reading ? { signal: reading, ...init } : init);
}

/** Called when the server says "sign in" (a password was set, or the session ended): the page asks for it. */
export const signedOut = new Set<() => void>();
client.use({ onRequest({ request }) { request.headers.set('X-Client', PAGE_ID); return request; } });  // events this page caused are known as its own
client.use({ onResponse({ response }) { if (response.status === 401 && !new URL(response.url).pathname.startsWith('/api/access')) signedOut.forEach(f => f()); } });
client.use({ onResponse({ response }) {  // not the gate's own question: it is what waits for the server
  if (proxyDown(response) && !new URL(response.url).pathname.startsWith('/api/access')) serverDown.forEach(f => f());
} });

/** The answer's data, or ApiError with the server's reason: ok(client.GET('/api/images/{iid}', { params: { path: { iid } } })). */
export async function ok<D>(call: Promise<{ data?: D; error?: unknown; response: Response }>): Promise<D> {
  let answer: Awaited<typeof call>;
  try { answer = await call; }
  catch (e) {  // no answer at all (fetch's TypeError): the server, or the network to it, is down
    if (!(e instanceof TypeError)) throw e;
    serverDown.forEach(f => f());
    throw new ApiError(UNREACHABLE, 0);
  }
  const { data, error, response } = answer;
  if (!response.ok) throw new ApiError(reason(error, response), response.status);
  return data as D;
}

/** A request to an address the API description does not have (an extension's own routes), handled as every other: the
 *  same headers, retries, sign in and refusals. */
export const request = <T>(method: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE', path: string, body?: unknown): Promise<T> =>
  ok((client as unknown as Record<string, (p: string, i: object) => Promise<{ data?: T; response: Response }>>)[method](path, body === undefined ? {} : { body }));

/** URLSearchParams from an object: arrays repeat the key, empty values are left out. */
export function query(p: Record<string, unknown>): string {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(p)) {
    if (v === undefined || v === null || v === '') continue;
    for (const x of Array.isArray(v) ? v : [v]) q.append(k, String(x));
  }
  return q.toString();
}

export const errorText = (e: unknown) => e instanceof Error ? e.message : String(e);
