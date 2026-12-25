// Where the current image is in the whole list (100 of 1000, whatever page it is on), and going to a place by its
// number. Counted as the arrows walk: the right arrow adds one.
import { useEffect, useState } from 'react';
import { session, useSession } from '../../store/session';
import { useUi } from '../../store/ui';
import { reading, scrollToCard } from './nav';
import { useGalleryPage } from './useGallery';

/** The card in this place of the page (from 0) is the current one, in view. */
export function select(at: number): void {
  const { items } = useGalleryPage.getState(), order = reading(), i = order[Math.min(at, order.length - 1)] ?? Math.min(at, items.length - 1);
  if (!items[i]) return;
  const s = session();
  s.set({ current: items[i].id, anchor: null, stack: null, ...(s.pickedAll ? {} : { picked: new Set<number>() }) });
  requestAnimationFrame(() => scrollToCard(i));
}

/** To the nth image of the list (from 1), on whatever page it is. */
export function goTo(n: number): void {
  const { page, pages, starts, size, total, jobs } = useGalleryPage.getState();
  const at = Math.max(1, Math.min(total + jobs, Math.round(n))) - 1;
  const on = Math.min(pages - 1, starts ? starts.findLastIndex(x => x <= at) : Math.floor(at / size));
  const within = at - (starts ? starts[on] : on * size);
  if (on === page) select(within);
  else useGalleryPage.setState({ page: on, land: within });
}

/** The image's place in the list and how long the list is; null for an image the gallery does not list. */
export function usePlace(id: number | null): { at: number; of: number } | null {
  const items = useGalleryPage(p => p.items), offset = useGalleryPage(p => p.offset), of = useGalleryPage(p => p.total + p.jobs);
  const drawn = useUi(u => [u.mode, u.group, u.x, u.y, u.z].join('|')), open = useSession(x => x.stack);  // what the reading order depends on
  const i = id == null ? -1 : items.findIndex(x => x.id === id);
  const [at, setAt] = useState(i);
  useEffect(() => {  // after the cards are drawn
    const k = i < 0 ? -1 : reading().indexOf(i);
    setAt(k < 0 ? i : k);
  }, [i, items, drawn, open]);
  return i < 0 || at < 0 ? null : { at: offset + at + 1, of: Math.max(of, offset + at + 1) };
}
