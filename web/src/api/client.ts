// Talking to ComfyShelf's server: JSON in and out; a refusal carries the server's reason as its message.

export class ApiError extends Error {
  constructor(message: string, readonly status: number) { super(message); }
}

async function reason(r: Response): Promise<string> {
  const text = await r.text();
  try { const d = JSON.parse(text).detail; return typeof d === 'string' ? d : JSON.stringify(d); } catch { return text || `${r.status} ${r.statusText}`; }
}

export async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const r = await fetch(url, init);
  if (!r.ok) throw new ApiError(await reason(r), r.status);
  return r.status === 204 ? (undefined as T) : r.json();
}

const send = (method: string) => <T>(url: string, body?: unknown, init: RequestInit = {}) =>
  request<T>(url, { method, headers: { 'content-type': 'application/json' }, body: body === undefined ? undefined : JSON.stringify(body), ...init });

export const get = <T>(url: string, init?: RequestInit) => request<T>(url, init);
export const post = send('POST');
export const put = send('PUT');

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
