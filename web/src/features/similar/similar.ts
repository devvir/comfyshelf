// Similar images: the gallery narrowed to the images that look like one, the closest first. What is asked for is
// three of the filters' values (like: the image, likeby: the measure, likecut: how close counts), kept with the
// other filters: every list that reads the filters reads them. While it is on, the gallery is sorted by closeness
// (the Sort list offers "Similarity" then, and any other order can be picked).
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import { queryClient } from '../../api/queries';
import type { components } from '../../api/schema';
import { ui, useUi } from '../../store/ui';
import type { MenuEntry } from '../../ui';

export type Measure = components['schemas']['Measure'];
export const SORT = 'similar';
const KEY = ['similar', 'measures'];

/** The measures of likeness, and how much of the library each can compare so far. */
export const useMeasures = () => useQuery({ queryKey: KEY, queryFn: () => ok(client.GET('/api/similar/measures')), staleTime: 15_000 });
const measures = () => queryClient.getQueryData<Measure[]>(KEY) ?? [];

/** What is asked for now: the image, the measure, and how close counts (null: the setting for that measure). */
export function useSimilar() {
  const like = useUi(u => u.p.like || ''), by = useUi(u => u.p.likeby || ''), cut = useUi(u => u.p.likecut ?? '');
  return like ? { id: Number(like), by: by || 'content', cut: cut === '' ? null : Number(cut) } : null;
}

const without = (p: Record<string, string>) => { const { like: _a, likeby: _b, likecut: _c, ...rest } = p; return rest; };

/** The images like this one, by a measure: the closest first, as close as the setting says. */
export function showSimilar(id: number, by: string) {
  const s = ui();
  s.set({ p: { ...without(s.p), like: String(id), likeby: by }, sort: SORT, desc: true });
}
/** Another measure for the same image: back to that measure's own setting. */
export const setMeasure = (by: string) => { const s = ui(); if (s.p.like) s.set({ p: { ...without(s.p), like: s.p.like, likeby: by } }); };
export const setCut = (cut: number) => { const s = ui(); s.set({ p: { ...s.p, likecut: String(cut) } }); };
export function clearSimilar() {
  const s = ui();
  s.set({ p: without(s.p), ...(s.sort === SORT ? { sort: 'made', desc: true } : {}) });
}

/** "Similar" in an image's menu: one entry per measure; one that can compare nothing yet says so. */
export function similarEntries(id: number): MenuEntry[] {
  const all = measures();
  if (!all.length) return [];
  return [{ label: 'Similar', sub: all.map(m => ({
    label: m.label, title: m.ready ? m.about : 'Nothing to compare yet', disabled: !m.ready, run: () => showSimilar(id, m.id),
  })) }];
}
