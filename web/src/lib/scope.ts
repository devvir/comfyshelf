// Which images a window acts on: this one, the selection, or everything shown in the gallery (the picker is ui's ScopePicker).
import { client, ok } from '../api/client';
import { listQuery, ui } from '../store/ui';
import { toast } from '../ui/notify';
import { shownWord } from '../features/gallery/shown';

export type Scope = 'one' | 'sel' | 'all';

/** word: what the window's file is ("image", "video"). */
export function scopes(sel: number, total: number, inGallery: boolean, word = 'image'): [Scope, string, number][] {
  const out: [Scope, string, number][] = [['one', `This ${word}`, 1]];
  if (sel > 1) out.push(['sel', `Selected (${sel})`, sel]);
  if (inGallery && total > Math.max(1, sel)) out.push(['all', `All shown (${total})`, total]);
  return out;
}

/** The image ids for a scope; everything shown is asked of the server (all pages, up to 1000). */
export async function scopeIds(scope: Scope, one: number, sel: number[]): Promise<number[]> {
  if (scope === 'one') return [one];
  if (scope === 'sel') return sel;
  const r = await ok(client.GET('/api/images/ids', { params: { query: listQuery(ui()) } }));
  if (r.usable > r.ids.length) toast(`Only the first ${r.ids.length} of ${r.usable} ${shownWord(ui().p.kind)} are included.`);
  return r.ids;
}
