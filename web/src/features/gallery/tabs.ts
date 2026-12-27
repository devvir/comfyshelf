// The gallery's tabs. A tab is a look at the library: its own filters, search, order, grouping, view and card size,
// the page it is on and how far down it is scrolled. Only the open tab is on screen; every other tab is a few values
// kept here, so a hundred tabs cost what one does. A tab shown again shows what it last showed at once (tabPages.ts),
// and reads its list quietly meanwhile.
//
// The open tab's look is the gallery's own state (the ui store: every view of the gallery reads it there, as before
// there were tabs). This file copies it into the open tab as it changes, and puts another tab's look in its place
// when that tab is opened. Which tab is open is ui's gtab: it is in the address and the browser's history with the
// rest (shell/stay.ts), so Back returns to the tab you were on.
//
// The selection is not a tab's: opening a tab, or making one, starts with nothing selected.
import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import { changingHands, onHands, perUser } from '../../store/kept';
import { session } from '../../store/session';
import { listSig, ui, useUi, type UiState } from '../../store/ui';
import { shownWord } from './shown';
import { returning, tabClosed, tabOpened } from './tabPages';
import { useGalleryPage } from './useGallery';

const LOOK = ['f', 'p', 'q', 'mode', 'x', 'y', 'z', 'layer', 'group', 'focus', 'sort', 'desc', 'thumb', 'across', 'like'] as const;
export type Look = Pick<UiState, typeof LOOK[number]>;
export interface GalleryTab { id: number; name: string; look: Look; page: number; scroll: number }

const lookOf = (u: UiState): Look => Object.fromEntries(LOOK.map(k => [k, u[k]])) as unknown as Look;
const same = (a: Look, b: Look) => LOOK.every(k => a[k] === b[k] || JSON.stringify(a[k]) === JSON.stringify(b[k]));
const copy = <T,>(v: T): T => JSON.parse(JSON.stringify(v)) as T;

// open: the tab whose look the gallery had when this was last written (ui's gtab says which tab is open: when the
// two differ as the page loads, the address named another tab, and the gallery takes that tab's look)
interface Tabs { tabs: GalleryTab[]; open: number; fresh: number | null }

export const useGalleryTabs = perUser(create<Tabs>()(persist(() => ({ tabs: [] as GalleryTab[], open: 0, fresh: null as number | null }),
  { name: 'comfyshelf.gallery.tabs', partialize: s => ({ tabs: s.tabs, open: s.open }) })), 'comfyshelf.gallery.tabs');

const openId = () => +ui().gtab || 1;
const scroller = () => document.querySelector<HTMLElement>('[data-gallery-view]');

/** The tabs, the open one among them: with none kept yet (the first visit, or another browser), the gallery as it is
 *  is the one tab. */
function tabs(): GalleryTab[] {
  const s = useGalleryTabs.getState();
  if (s.tabs.some(t => t.id === openId())) return s.tabs;
  const mine: GalleryTab = { id: openId(), name: '', look: copy(lookOf(ui())), page: 0, scroll: 0 };
  const all = [...s.tabs, mine];
  useGalleryTabs.setState({ tabs: all, open: mine.id });
  return all;
}
export const useOpenTab = () => useUi(u => +u.gtab || 1);
/** The tabs, for the strip. */
export const useTabs = () => useGalleryTabs(s => s.tabs);

const put = (id: number, change: Partial<GalleryTab>) =>
  useGalleryTabs.setState({ tabs: tabs().map(t => t.id === id ? { ...t, ...change } : t) });

/** Nothing selected, no stack open, no card current: as a tab starts. */
const unselect = () => session().set({ picked: new Set(), anchor: null, stack: null, stale: new Set(), current: null });

/** Where the gallery is scrolled to, put back once its cards are laid out (a few frames: the list may still be coming). */
function scrollTo(y: number) {
  let tries = 30;
  const go = () => {
    const el = scroller();
    if (el) el.scrollTop = y;
    if ((!el || Math.abs(el.scrollTop - y) > 2) && tries-- > 0) requestAnimationFrame(go);
  };
  requestAnimationFrame(go);
}

/** The gallery takes the open tab's look, when it is not the one it has (the address named another tab as the page
 *  loaded; the page changed hands). */
function settle() {
  const t = tabs().find(v => v.id === openId())!, had = useGalleryTabs.getState().open;
  tabOpened(ui().gtab);
  if (same(t.look, lookOf(ui()))) { if (had !== t.id) useGalleryTabs.setState({ open: t.id }); return; }
  if (had === t.id) put(t.id, { look: copy(lookOf(ui())) });  // the same tab as before: the gallery as it is is the tab's look
  else { useGalleryTabs.setState({ open: t.id }); ui().set(copy(t.look)); }
}

// the open tab follows the gallery; another tab opened (here, by the browser's Back, by an address) takes its place
useUi.subscribe((s, was) => {
  if (changingHands()) return;  // another user's state being read in: settled once it is all there (onHands)
  if (s.gtab === was.gtab) {
    if (LOOK.some(k => s[k] !== was[k])) put(+s.gtab || 1, { look: copy(lookOf(s)) });
    return;
  }
  const to = +s.gtab || 1, from = +was.gtab || 1;
  const all = useGalleryTabs.getState().tabs, target = all.find(t => t.id === to);
  if (!target) { ui().set({ gtab: was.gtab }); return; }  // a step of the history to a tab closed since: stay
  // (the tab left has its look already: it followed the gallery. Where it was is read off the page now)
  if (all.some(t => t.id === from)) put(from, { page: useGalleryPage.getState().page, scroll: scroller()?.scrollTop ?? 0 });
  tabOpened(s.gtab);
  useGalleryTabs.setState({ open: to });
  if (!same(target.look, lookOf(s))) {
    returning(listSig({ ...s, ...target.look }), target.page);
    ui().set(copy(target.look));
  }
  useGalleryPage.setState({ page: target.page });
  unselect();
  scrollTo(target.scroll);
});
settle();
onHands(settle);

/** Another tab opened: the gallery shows its look, where it was. */
export function openTab(id: number) {
  if (id === openId() || !tabs().some(t => t.id === id)) return;
  ui().set({ gtab: String(id) });
}

/** A new tab, a copy of the open one (not its selection), beside it, and opened. It shows the same list: only the
 *  tab itself says something happened, so it is shown arriving (fresh, for a moment). */
export function newTab() {
  const all = tabs(), cur = openId(), at = all.findIndex(t => t.id === cur);
  const here = { look: copy(lookOf(ui())), page: useGalleryPage.getState().page, scroll: scroller()?.scrollTop ?? 0 };
  const id = Math.max(...all.map(t => t.id)) + 1;
  const made: GalleryTab = { id, name: '', ...copy(here) };
  useGalleryTabs.setState({ tabs: [...all.slice(0, at), { ...all[at], ...here }, made, ...all.slice(at + 1)], fresh: id });
  setTimeout(() => { if (useGalleryTabs.getState().fresh === id) useGalleryTabs.setState({ fresh: null }); }, FRESH_MS);
  ui().set({ gtab: String(id) });
}
export const FRESH_MS = 900;

/** A tab closed (never the last one). The open one closed: the tab after it is opened, or the one before. */
export function closeTab(id: number) {
  const all = tabs(), at = all.findIndex(t => t.id === id);
  if (at < 0 || all.length < 2) return;
  if (id === openId()) openTab((all[at + 1] ?? all[at - 1]).id);
  useGalleryTabs.setState({ tabs: useGalleryTabs.getState().tabs.filter(t => t.id !== id) });
  tabClosed(String(id));
}

/** Every other tab closed. */
export function closeOthers(id: number) {
  openTab(id);
  for (const t of tabs()) if (t.id !== id) tabClosed(String(t.id));
  useGalleryTabs.setState({ tabs: useGalleryTabs.getState().tabs.filter(t => t.id === id) });
}

/** The tabs in another order (one dragged, or moved from its menu). */
export function orderTabs(ids: number[]) {
  const at = new Map(ids.map((id, i) => [id, i]));
  useGalleryTabs.setState({ tabs: [...tabs()].sort((a, b) => (at.get(a.id) ?? Infinity) - (at.get(b.id) ?? Infinity)) });
}

/** A tab named by its user ('' : named by what it shows again). */
export const renameTab = (id: number, name: string) => put(id, { name: name.trim() });

/** A tab's name: the one given, else what it shows, said shortly. */
export function tabLabel(t: Pick<GalleryTab, 'name' | 'look'>): string {
  if (t.name) return t.name;
  const l = t.look, picked = Object.values(l.f).flat();
  if (l.like) return 'Similar';
  if (l.q) return l.q;
  if (picked.length) return picked.length > 1 ? `${picked[0]} +${picked.length - 1}` : picked[0];
  if (l.p.trashed === '1' && l.p.kept === '0') return 'Trash';
  return l.mode === 'compare' ? 'Matrix' : l.p.kind === 'all' ? 'Everything' : `All ${shownWord(l.p.kind)}`;
}
