// Similar images: a view of the gallery of its own. It lists the images that look like one, the closest first, and
// nothing else: the sidebar's filters are left as they are and do not apply. Closing it (×, or Back) returns to the
// gallery as it was, on the page it was on (useGallery). What is asked for is one value in the store (ui.like); everything that
// lists "what the gallery shows" reads it through listQuery.
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import { queryClient } from '../../api/queries';
import type { components } from '../../api/schema';
import { ui, useUi, type Like } from '../../store/ui';
import type { MenuEntry } from '../../ui';

export type Measure = components['schemas']['Measure'];
export const SORT = 'similar';
const KEY = ['similar', 'measures'];

/** The measures of likeness, and how much of the library each can compare so far. */
// kept while the page is open (gcTime): the image menu reads them with nothing else watching, and the cache's usual
// five minutes would drop them, leaving Similar out of the next menu
const query = { queryKey: KEY, queryFn: () => ok(client.GET('/api/similar/measures')), staleTime: 15_000, gcTime: Infinity };
export const useMeasures = () => useQuery(query);
/** As the page has them, for a menu built at once; none yet: asked for now, for the next menu. */
export const measures = () => {
  const have = queryClient.getQueryData<Measure[]>(KEY);
  if (!have) void queryClient.prefetchQuery(query);
  return have ?? [];
};

/** How many images look like this one, by each measure (the side panel). */
export const useNear = (id: number) => useQuery({ queryKey: ['similar', 'near', id], queryFn: () => ok(client.GET('/api/similar/{iid}', { params: { path: { iid: id } } })), staleTime: 15_000 });

export const useSimilar = () => useUi(u => u.like);

/** Open the images like this one, by a measure: the closest first, as close as the setting says. */
export const showSimilar = (id: number, by: string) => ui().set({ like: { id, by, cut: null, sort: SORT, desc: true } });
const change = (to: Partial<Like>) => { const s = ui(); if (s.like) s.set({ like: { ...s.like, ...to } }); };
/** Another measure for the same image: back to that measure's own setting. */
export const setMeasure = (by: string) => change({ by, cut: null });
export const setCut = (cut: number) => change({ cut });
export const setOrder = (to: { sort?: string; desc?: boolean }) => change(to);
export const closeSimilar = () => ui().set({ like: null });

/** "Similar" in an image's menu: one entry per measure; one that can compare nothing yet says so. */
export function similarEntries(id: number): MenuEntry[] {
  const all = measures();
  if (!all.length) return [];
  return [{ id: 'image.similar', label: 'Similar', sub: all.map(m => ({
    id: `image.similar.${m.id}`, label: m.label, title: m.ready ? m.about : 'Nothing to compare yet', disabled: !m.ready, run: () => showSimilar(id, m.id),
  })) }];
}
