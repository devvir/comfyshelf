// A picture from the device kept apart from the gallery (the server's owned.py): an extension's own, or one brought
// for a single task. It has an id and is read like any picture; the gallery never lists it.
import type { Card } from '../../api/types';

/** The owner of pictures brought for one task (the top bar's New task). */
export const TASKS = 'tasks';

export async function keepOwn(owner: string, f: File): Promise<Card> {
  const r = await fetch(`/api/owned/${encodeURIComponent(owner)}?${new URLSearchParams({ name: f.name })}`, { method: 'POST', body: f, headers: { 'content-type': f.type || 'application/octet-stream' } });
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof body.detail === 'string' ? body.detail : `${r.status} ${r.statusText}`);
  return body as Card;
}
export const dropOwn = (owner: string, id: number) => fetch(`/api/owned/${encodeURIComponent(owner)}/${id}`, { method: 'DELETE' }).then(() => undefined, () => undefined);
