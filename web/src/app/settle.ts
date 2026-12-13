// After images change in place (stars, a collection, any attribute): the gallery's cards as they are now.
import { K } from '../api/keys';
import { client, ok } from '../api/client';
import { queryClient, refresh } from '../api/queries';
import type { ImagesPage } from '../api/types';
import { session } from '../store/session';
import { listQuery, ui } from '../store/ui';

/** Images just changed (stars, a collection, any attribute), or prompts (every image of each): their cards as they
 *  are now, the counts and lists that show them. A card no longer matching the filters stays where it is, dimmed
 *  ("Not in this view"), until the gallery is next refreshed: nothing moves under the pointer, and the change can be
 *  undone in place. */
export async function settle(changed: number[], prompts: string[] = []) {
  void refresh.labels();
  // only the cards on the pages shown need to be read again (a selection can be thousands of images)
  const shown = queryClient.getQueriesData<ImagesPage>({ queryKey: [K.images] }).flatMap(([, d]) => d?.items ?? []);
  const ofPrompts = new Set(prompts), onPages = new Set(shown.map(x => x.id));
  const ids = [...new Set([...changed, ...shown.filter(x => x.prompt_hash && ofPrompts.has(x.prompt_hash)).map(x => x.id)])];
  if (!ids.length) return;
  const u = ui();
  const shownIds = ids.filter(id => onPages.has(id));
  const { sort: _s, desc: _d, ...listed } = listQuery(u);  // which of them are still listed: the order does not matter
  try {
    const r = await ok(client.POST('/api/images/still', { params: { query: listed }, body: { ids: shownIds } }));
    const now = new Map(r.items.map(x => [x.id, x]));
    queryClient.setQueriesData<ImagesPage>({ queryKey: [K.images] }, d => d && { ...d, items: d.items.map(x => now.get(x.id) ?? x) });
    void queryClient.invalidateQueries({ queryKey: [K.images], refetchType: 'none' });  // kept as shown now; fetched again when next asked for
    const these = new Set(ids);
    void queryClient.invalidateQueries({ queryKey: [K.image], predicate: q => these.has(q.queryKey[1] as number) });
    const stale = new Set(session().stale);
    for (const id of ids) stale.delete(id);
    for (const id of r.out) stale.add(id);
    session().set({ stale });
  } catch { void refresh.images(); }  // not known: the gallery as it is now
}
