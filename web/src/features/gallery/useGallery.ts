// What the gallery shows: the prompts in the filters (for the navigator), the focused prompt (fixed up
// when it's no longer there), and the page of images.
import { useEffect, useMemo, useRef } from 'react';
import { create } from 'zustand';
import { localPages, queryClient, useImages, usePref, usePromptNav } from '../../api/queries';
import { useAttributesRead } from '../attributes/api';
import { lastGallery, listKey, useLastGallery } from './last';
import type { Card, NavPrompt } from '../../api/types';
import { filterQuery, listQuery, listSig, focusOn, useUi } from '../../store/ui';
import { keepList, keptList, startPage } from './tabPages';
import { session, useSession } from '../../store/session';
import { inPin, type Pin } from '../../lib/stack';
import { select } from './places';
import { makingFirst } from '../../lib/making';

export const pageSize = (mode: string) => mode === 'compare' ? 1000 : 200;
export const CUSTOM = 'custom';  // the sort the user arranges by dragging (rows and columns)
export const MAX_PLACED = 1200;  // rows kept in a custom order: what an address can carry
/** The page shown, and its images (for the keys, menus and the side panel). */
export const useGalleryPage = create<{ page: number; pages: number; items: Card[]; nav: NavPrompt[]; total: number; query: Record<string, unknown> | null;
  offset: number; jobs: number; starts: number[] | null; size: number;  // where this page is in the whole list, and where each page starts (starts: pages of whole rows; else each holds size)
  land: 'first' | 'last' | number | null }>(  // land: this page was turned to for one of its cards, the current one once it is read: its first (the arrows), its last (going back), or the one in this place (goTo)
  () => ({ page: 0, pages: 1, items: [], nav: [], total: 0, offset: 0, jobs: 0, starts: null, size: 200, query: null, land: null }));  // query: what lists them all (the search and order, no page)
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
  // what is listed: the filters, the focused prompt and the order; or, while Similar is open, the images like one
  const list = useMemo(() => listQuery(u), [u.f, u.q, u.p, u.like, u.focus, u.mode, u.sort, u.desc]);  // eslint-disable-line react-hooks/exhaustive-deps
  const like = !!u.like;
  const nav = usePromptNav(filters, cmp ? u.x.join(',') : '');
  const navList = useMemo(() => (nav.data || []).filter(p => !cmp || p.span >= 2), [nav.data, cmp]);
  const focus = like ? '' : u.focus[u.mode];
  // every prompt's images (no prompt focused) do not depend on which prompts there are: asked for at once, beside them
  const valid = like || focus === '' || (!!nav.data && !nav.isPlaceholderData && focus !== null && navList.some(p => p.hash === focus));

  // a prompt no longer listed falls back: gallery to All, compare to its first prompt (also the first time).
  // Compare takes that prompt's own axes once; if those leave it out too, the next one is taken as it is.
  const fixed = useRef(false);
  useEffect(() => {
    if (like || !nav.data || nav.isPlaceholderData) return;
    if (valid) { fixed.current = false; return; }
    const to = cmp ? navList[0]?.hash || '' : '';
    if (!fixed.current && cmp) { fixed.current = true; focusOn({ focus: to }); }
    else useUi.getState().set({ focus: { ...useUi.getState().focus, [u.mode]: to } });
  }, [like, nav.data, nav.isPlaceholderData, valid, cmp, navList, u.mode]);

  const size = pageSize(u.mode);
  // in rows (grouped, or the Matrix's rows) a page is whole rows, in the gallery's order (the server ranks them)
  const rows = (cmp ? u.x : u.group ? [u.group] : []).join(',');
  const minRows = usePref<number>('gallery.pages.min_rows') ?? 10, minImages = usePref<number>('gallery.pages.min_images') ?? 200;
  // the Custom sort: the rows as arranged here, named to the server (it pages them in that order)
  const custom = rows && list.sort === CUSTOM ? (u.rowOrder[rows] ?? []).slice(0, MAX_PLACED).join(',') : '';
  const params = useMemo(() => rows
    ? { ...list, rows, page, min_rows: minRows, min_images: minImages, ...(custom ? { custom } : {}) }
    : { ...list, limit: size, offset: page * size },
  [list, size, page, rows, minRows, minImages, custom]);
  const space = (queryClient.getQueryData(['access']) as { profile?: { id?: number } } | undefined)?.profile?.id ?? null;
  const kept = listKey(space, params);
  // shown at once, before the server answers: what a tab last showed of this very list (a tab opened again), or the
  // gallery as it was when the page was last open
  const images = useImages(params, valid, () => keptList(kept) ?? lastGallery(kept));
  useEffect(() => {
    if (!images.data || images.isPlaceholderData) return;
    useLastGallery.getState().keep(kept, images.data);
    keepList(kept, images.data);
  }, [images.data, images.isPlaceholderData, kept]);

  // something else listed (filters, focus, order): the first page, nothing selected. Similar opened over the gallery
  // remembers the page it was opened from, and closing it returns there
  const key = listSig(u);
  const lastKey = useRef(key), wasLike = useRef(like), from = useRef(0);
  useEffect(() => {
    if (lastKey.current === key) return;
    lastKey.current = key;
    const opened = like && !wasLike.current, closed = !like && wasLike.current;
    wasLike.current = like;
    if (opened) from.current = useGalleryPage.getState().page;
    useGalleryPage.setState({ page: closed ? from.current : startPage(key) });  // (a tab opened again: the page it was on)
    session().set({ picked: new Set(), anchor: null, stack: null, stale: new Set() });
  }, [key]);  // eslint-disable-line react-hooks/exhaustive-deps
  // another page: nothing of it is selected, unless everything is (then its cards are too: GalleryView keeps them so)
  useEffect(() => { session().set({ ...(session().pickedAll ? {} : { picked: new Set<number>() }), stack: null, stale: new Set() }); }, [page]);
  // the gallery fetched again (Refresh, new images): cards that left the filters are gone, nothing is dimmed
  const fetching = images.isFetching, wasFetching = useRef(false);
  useEffect(() => {
    if (wasFetching.current && !fetching && session().stale.size) session().set({ stale: new Set() });
    wasFetching.current = fetching;
  }, [fetching]);

  // past the last page (images deleted): the last one there is
  const total = images.data?.total ?? 0;
  const pages = images.data?.pages ?? Math.max(1, Math.ceil(total / size));
  useEffect(() => {
    if (images.data && page > 0 && page >= pages) useGalleryPage.setState({ page: Math.max(0, pages - 1) });
  }, [images.data, page, pages]);

  // what was read is published once, in useGalleryPage: every view (this one's too) reads the page from there, so no
  // two of them can show different lists
  const newest = (list.sort === 'made' && list.desc !== false) || list.sort === CUSTOM;  // Generated, newest first (also within a custom row)
  const read: Card[] = useMemo(() => newest ? makingFirst(images.data?.items ?? []) : images.data?.items ?? [], [images.data, newest]);
  // the side panel's image changed out of the filters (marked clean in a view of flagged ones, a star taken in a
  // view of rated ones) and the list read again without it: the panel moves on to the image after it, as it does
  // when its image is deleted, or to the one before when it was the last. (Left as it was, the panel's keys found
  // no such card and went to the first of the page.)
  const ready = useAttributesRead();  // the cards are shown whole: drawn before, their captions grew under the pointer, and their menus lacked entries
  const stale = useSession(x => x.stale), left = useRef(stale);
  if (stale.size) left.current = stale;
  useEffect(() => {
    // the list could not be read (the server refused it): the cards shown stay, and the gallery says why (GalleryView);
    // published empty, they would read as a library with nothing in it
    if (!ready || images.error && !images.data) return;
    const before = useGalleryPage.getState().items, ss = session(), cur = ss.current;
    if (ss.detail?.kind === 'current' && cur != null && left.current.has(cur) && !read.some(x => x.id === cur)) {
      const still = new Set(read.map(x => x.id)), i = before.findIndex(x => x.id === cur);
      const fits = (x: Card) => still.has(x.id) && !x.making;
      const to = i < 0 ? undefined : before.slice(i + 1).find(fits) ?? before.slice(0, i).reverse().find(fits);
      ss.set(to ? { current: to.id } : { detail: null });
    }
    left.current = session().stale;  // (used: what leaves from now on is told anew)
    useGalleryPage.setState({ items: read, total, pages, query: list, offset: images.data?.offset ?? 0, jobs: images.data?.jobs ?? 0, starts: images.data?.starts ?? null, size });
    // the arrows went past the page's last card (or before its first): this page's own cards are here now, and the
    // step ends on the first of them (the last, going back)
    const land = useGalleryPage.getState().land;
    if (land != null && !images.isPlaceholderData && images.data) {
      useGalleryPage.setState({ land: null });
      if (typeof land === 'number') requestAnimationFrame(() => select(land));  // (once drawn: a place is counted as the cards read on screen)
      const made = read.filter(x => !x.making), to = typeof land === 'number' ? null : land === 'first' ? made[0] : made[made.length - 1];
      if (to) {
        session().set({ current: to.id, anchor: null, ...(session().pickedAll ? {} : { picked: new Set<number>() }) });
        requestAnimationFrame(() => document.querySelector(`[data-gallery] [data-i="${galleryItems().findIndex(x => x.id === to.id)}"]`)?.scrollIntoView({ block: 'nearest', inline: 'nearest' }));
      }
    }
  }, [ready, read, total, pages, list, images.isPlaceholderData, images.error]);  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { useGalleryPage.setState({ nav: navList }); }, [navList]);
  const shown = useGalleryPage();
  return { items: shown.items, total: shown.total, pages: shown.pages, rows: !!rows, navList, focus, page, size,
    // loading: something else is being listed (filters, order, page), and the old cards stand in until it comes.
    // A refresh of the same list (new images, a change elsewhere) reads quietly: the cards stay usable meanwhile
    // (a page worked out here from the one before is what will be listed: not dimmed while the server confirms it)
    loading: !valid || !ready || nav.isPlaceholderData || (images.isPlaceholderData && !(images.data && localPages.has(images.data))) || (images.isPending && images.fetchStatus === 'fetching'),
    // confirming: the page shown was worked out here (cards taken away at once); the server's answer is on its way
    confirming: images.isPlaceholderData && !!images.data && localPages.has(images.data),
    error: nav.error || images.error };
}
