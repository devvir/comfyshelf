// Which images a window acts on: this one, the selection, or everything shown in the gallery (the picker is ui's ScopePicker).
import { client, ok } from '../api/client';
import { filterQuery, focusOf, ui } from '../store/ui';
import { toast } from '../ui/notify';

export type Scope = 'one' | 'sel' | 'all';

export function scopes(sel: number, total: number, inGallery: boolean): [Scope, string, number][] {
  const out: [Scope, string, number][] = [['one', 'This image', 1]];
  if (sel > 1) out.push(['sel', `Selected (${sel})`, sel]);
  if (inGallery && total > Math.max(1, sel)) out.push(['all', `All shown (${total})`, total]);
  return out;
}

/** The image ids for a scope; everything shown is asked of the server (all pages, up to 1000). */
export async function scopeIds(scope: Scope, one: number, sel: number[]): Promise<number[]> {
  if (scope === 'one') return [one];
  if (scope === 'sel') return sel;
  const u = ui(), focus = focusOf(u);
  const r = await ok(client.GET('/api/images/ids', { params: { query: { ...filterQuery(u), focus: focus || '', sort: u.sort, desc: u.desc } } }));
  if (r.usable > r.ids.length) toast(`Only the first ${r.ids.length} of ${r.usable} images are included.`);
  return r.ids;
}
