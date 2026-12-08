// Talking to ComfyShelf's server, typed from its API description (schema.d.ts, generated: npm run api): a
// path, its parameters, a body and the answer are all checked. A refusal throws, carrying the server's reason.
import createClient from 'openapi-fetch';
import type { paths } from './schema';
import { PAGE_ID } from '../lib/events';

export class ApiError extends Error {
  constructor(message: string, readonly status: number) { super(message); }
}

const reason = (e: unknown, r: Response): string => {
  const d = (e as { detail?: unknown } | undefined)?.detail;
  return typeof d === 'string' ? d : d !== undefined ? JSON.stringify(d) : typeof e === 'string' && e ? e : `${r.status} ${r.statusText}`;
};

export const client = createClient<paths>({ querySerializer: { array: { style: 'form', explode: true } } });

/** Called when the server says "sign in" (a password was set, or the session ended): the page asks for it. */
export const signedOut = new Set<() => void>();
client.use({ onRequest({ request }) { request.headers.set('X-Client', PAGE_ID); return request; } });  // events this page caused are known as its own
client.use({ onResponse({ response }) { if (response.status === 401 && !new URL(response.url).pathname.startsWith('/api/access')) signedOut.forEach(f => f()); } });

/** The answer's data, or ApiError with the server's reason: ok(client.GET('/api/images/{iid}', { params: { path: { iid } } })). */
export async function ok<D>(call: Promise<{ data?: D; error?: unknown; response: Response }>): Promise<D> {
  const { data, error, response } = await call;
  if (!response.ok) throw new ApiError(reason(error, response), response.status);
  return data as D;
}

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
