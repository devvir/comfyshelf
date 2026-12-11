// What the gallery shows: the prompts in the filters (for the navigator), the focused prompt (fixed up
// when it's no longer there), and the page of images.
import { useEffect, useMemo, useRef } from 'react';
import { create } from 'zustand';
import { useImages, usePref, usePromptNav, useStatus } from '../../api/queries';
import type { Card, NavPrompt } from '../../api/types';
import { filterQuery, focusOn, useUi } from '../../store/ui';
import { useLiveFrame } from '../preview/LivePreview';
import { session, useSession } from '../../store/session';
import { inPin, type Pin } from '../../lib/stack';

export const pageSize = (mode: string) => mode === 'compare' ? 1000 : 200;
/** The page shown, and its images (for the keys, menus and the side panel). */
export const useGalleryPage = create<{ page: number; pages: number; items: Card[]; nav: NavPrompt[]; total: number }>(() => ({ page: 0, pages: 1, items: [], nav: [], total: 0 }));
/** The cards the keys, clicks and menus act on: the page's, or the pinned stack's while one is pinned (StackPanel). */
export const galleryItems = () => inStack(useGalleryPage.getState().items, session().stack, useUi.getState().z);
export const useGalleryItems = () => {
  const items = useGalleryPage(p => p.items), stack = useSession(x => x.stack), z = useUi(u => u.z);
  return useMemo(() => inStack(items, stack, z), [items, stack, z]);
};
const inStack = (items: Card[], stack: Pin | null, z: string[]) => stack ? inPin(items, z, stack) : items;

export function useGallery() {
  const u = useUi();
  const page = useGalleryPage(p => p.page);
  const cmp = u.mode === 'compare';
  const filters = useMemo(() => filterQuery(u), [u.f, u.q, u.p]);  // eslint-disable-line react-hooks/exhaustive-deps
  const nav = usePromptNav(filters, cmp ? u.x.join(',') : '');
  const navList = useMemo(() => (nav.data || []).filter(p => !cmp || p.span >= 2), [nav.data, cmp]);
  const focus = u.focus[u.mode];
  const valid = !!nav.data && !nav.isPlaceholderData && (focus === '' ? true : focus !== null && navList.some(p => p.hash === focus));

  // a prompt no longer listed falls back: gallery to All, compare to its first prompt (also the first time).
  // Compare takes that prompt's own axes once; if those leave it out too, the next one is taken as it is.
  const fixed = useRef(false);
  useEffect(() => {
    if (!nav.data || nav.isPlaceholderData) return;
    if (valid) { fixed.current = false; return; }
    const to = cmp ? navList[0]?.hash || '' : '';
    if (!fixed.current && cmp) { fixed.current = true; focusOn({ focus: to }); }
    else useUi.getState().set({ focus: { ...useUi.getState().focus, [u.mode]: to } });
  }, [nav.data, nav.isPlaceholderData, valid, cmp, navList, u.mode]);

  const size = pageSize(u.mode);
  // the image being made (the running job's, or the last one's until it arrives): listed where it will be
  const st = useStatus().data, making = st?.task?.ours ? st.task.prompt_id : '';
  // in rows (grouped, or the Matrix's rows) a page is whole rows, in the gallery's order (the server ranks them)
  const rows = (cmp ? u.x : u.group ? [u.group] : []).join(',');
  const minRows = usePref<number>('gallery.pages.min_rows') ?? 10, minImages = usePref<number>('gallery.pages.min_images') ?? 200;
  const params = useMemo(() => rows
    ? { ...filters, focus: focus || '', sort: u.sort, desc: u.desc, rows, page, min_rows: minRows, min_images: minImages, making }
    : { ...filters, focus: focus || '', sort: u.sort, desc: u.desc, limit: size, offset: page * size, making },
  [filters, focus, u.sort, u.desc, size, page, making, rows, minRows, minImages]);
  const images = useImages(params, valid);
  // the image being made shows once this job has a frame of its own (not before, nor with the previous job's), and
  // while the engine works on it; then the image itself takes its place
  const framed = !!useLiveFrame(making || null) && st?.running_id === making;
  const hidden = !framed && !!images.data?.items.some(x => x.making) ? 1 : 0;

  // new filters, focus, order: the first page, nothing selected
  const key = JSON.stringify([filters, focus, u.sort, u.desc, u.mode, rows]);
  const lastKey = useRef(key);
  useEffect(() => {
    if (lastKey.current === key) return;
    lastKey.current = key;
    useGalleryPage.setState({ page: 0 });
    session().set({ picked: new Set(), anchor: null, stack: null, stale: new Set() });
  }, [key]);
  useEffect(() => { session().set({ picked: new Set(), stack: null, stale: new Set() }); }, [page]);
  // the gallery fetched again (Refresh, new images): cards that left the filters are gone, nothing is dimmed
  const fetching = images.isFetching, wasFetching = useRef(false);
  useEffect(() => {
    if (wasFetching.current && !fetching && session().stale.size) session().set({ stale: new Set() });
    wasFetching.current = fetching;
  }, [fetching]);

  // past the last page (images deleted): the last one there is
  const total = (images.data?.total ?? 0) - hidden;
  const pages = images.data?.pages ?? Math.max(1, Math.ceil(total / size));
  useEffect(() => {
    if (images.data && page > 0 && page >= pages) useGalleryPage.setState({ page: Math.max(0, pages - 1) });
  }, [images.data, page, pages]);

  const items: Card[] = useMemo(() => (images.data?.items ?? []).filter(x => !x.making || framed), [images.data, framed]);
  useEffect(() => { useGalleryPage.setState({ items, total, pages }); }, [items, total, pages]);
  useEffect(() => { useGalleryPage.setState({ nav: navList }); }, [navList]);
  return { items, total, pages, rows: !!rows, navList, focus, page, size, loading: nav.isFetching || images.isFetching || !valid, error: nav.error || images.error };
}
