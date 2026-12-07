// After images change in place (stars, a collection, any attribute): the gallery's cards as they are now.
import { client, ok } from '../../api/client';
import { queryClient, refresh } from '../../api/queries';
import type { ImagesPage } from '../../api/types';
import { session } from '../../store/session';
import { filterQuery, ui } from '../../store/ui';

/** Images just changed (stars, a collection, any attribute): their cards as they are now, the counts and lists that
 *  show them. A card no longer matching the filters stays where it is, dimmed ("Not in this view"), until the gallery
 *  is next refreshed: nothing moves under the pointer, and the change can be undone in place. */
export async function settle(ids: number[]) {
  void refresh.labels();
  if (!ids.length) return;
  const u = ui();
  try {
    const r = await ok(client.GET('/api/images/still', { params: { query: { ...filterQuery(u), focus: u.focus[u.mode] || '', ids } } }));
    const now = new Map(r.items.map(x => [x.id, x]));
    queryClient.setQueriesData<ImagesPage>({ queryKey: ['images'] }, d => d && { ...d, items: d.items.map(x => now.get(x.id) ?? x) });
    void queryClient.invalidateQueries({ queryKey: ['images'], refetchType: 'none' });  // kept as shown now; fetched again when next asked for
    for (const id of ids) void queryClient.invalidateQueries({ queryKey: ['image', id] });
    const stale = new Set(session().stale);
    for (const id of ids) stale.delete(id);
    for (const id of r.out) stale.add(id);
    session().set({ stale });
  } catch { void refresh.images(); }  // not known: the gallery as it is now
}
