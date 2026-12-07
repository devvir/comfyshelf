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
  // only the cards on the pages shown need to be read again (a selection can be thousands of images)
  const onPages = new Set(queryClient.getQueriesData<ImagesPage>({ queryKey: ['images'] }).flatMap(([, d]) => d?.items.map(x => x.id) ?? []));
  const shownIds = ids.filter(id => onPages.has(id));
  try {
    const r = await ok(client.POST('/api/images/still', { params: { query: { ...filterQuery(u), focus: u.focus[u.mode] || '' } }, body: { ids: shownIds } }));
    const now = new Map(r.items.map(x => [x.id, x]));
    queryClient.setQueriesData<ImagesPage>({ queryKey: ['images'] }, d => d && { ...d, items: d.items.map(x => now.get(x.id) ?? x) });
    void queryClient.invalidateQueries({ queryKey: ['images'], refetchType: 'none' });  // kept as shown now; fetched again when next asked for
    const changed = new Set(ids);
    void queryClient.invalidateQueries({ queryKey: ['image'], predicate: q => changed.has(q.queryKey[1] as number) });
    const stale = new Set(session().stale);
    for (const id of ids) stale.delete(id);
    for (const id of r.out) stale.add(id);
    session().set({ stale });
  } catch { void refresh.images(); }  // not known: the gallery as it is now
}
