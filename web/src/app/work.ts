// Work tabs: beside the bar's fixed tabs, one for each thing being worked on in an app of its own (a project of the
// video editor). Opening something adds its tab, or goes to it when it is open already; going elsewhere leaves it
// there; its cross closes it, which only closes the tab. They are kept over a reload, each space its own.
//
// What opens in them is an app: a feature with one has an app.tsx exporting `apps` (AppDefs), found here by file name,
// or an extension's `apps`. The page is on a work tab when ui's tab is its id: "editor" (the app's own first page) or
// "editor/project_12" (something open in it), which is also its address.
import type { ComponentType } from 'react';
import { byOrder, point } from '../lib/points';
import { ui, useUi, type OpenWork } from '../store/ui';
import type { IconName, MenuEntry } from '../ui';
import { TABS } from './tabs';
import { accessNow, useAccess } from './who';

export interface AppProps {
  /** What this tab is on: whatever the app opened it with; '' for the app's first page. */
  item: string;
  /** This tab goes on to something else of the app's ('': its first page). */
  turn: (item: string, title?: string) => void;
  /** The tab's name, once it is known or when it changes. */
  rename: (title: string) => void;
}
export interface AppDef {
  id: string;
  label: string;
  icon: IconName;
  /** Among the icons at the right of the bar, smallest first. */
  order: number;
  View: ComponentType<AppProps>;
  /** What its icon and its tabs offer with a right click: to begin something, open something, its settings. Each must also be
   * reached from its first page. */
  menu?: () => MenuEntry[];
}

const found = import.meta.glob<{ apps: AppDef[] }>('../features/*/app.tsx', { eager: true });
export const apps = point<AppDef>('apps', Object.values(found).flatMap(m => m.apps), byOrder);

export const idOfWork = (w: Pick<OpenWork, 'app' | 'item'>) => w.item ? `${w.app}/${w.item}` : w.app;
const parts = (tab: string) => { const i = tab.indexOf('/'); return i < 0 ? { app: tab, item: '' } : { app: tab.slice(0, i), item: tab.slice(i + 1) }; };
/** The app a tab's id names, and what it is on; none for a fixed tab, or while no such app is there. */
export const workOf = (tab: string): { app: AppDef; item: string } | null => {
  if (TABS.some(t => t.id === tab)) return null;
  const { app, item } = parts(tab), def = apps.all().find(a => a.id === app);
  return def ? { app: def, item } : null;
};

const spaceNow = () => accessNow()?.profile?.id ?? null;
const here = (w: OpenWork, space = spaceNow()) => w.space === space;
/** The work tabs open in this space whose app is there, in the order they were opened. */
export const workNow = () => ui().work.filter(w => here(w) && apps.all().some(a => a.id === w.app));
export function useWork(): (OpenWork & { id: string; def: AppDef })[] {
  const list = useUi(u => u.work), all = apps.use(), space = useAccess().data?.profile?.id ?? null;
  return list.filter(w => here(w, space)).flatMap(w => { const def = all.find(a => a.id === w.app); return def ? [{ ...w, id: idOfWork(w), def }] : []; });
}

const same = (w: OpenWork, app: string, item: string) => w.app === app && w.item === item && here(w);
const labelOf = (app: string) => apps.all().find(a => a.id === app)?.label ?? app;

/** Opens something of an app in a tab of its own, or goes to its tab. item '': the app's first page. */
export function openWork(app: string, item = '', title?: string) {
  const { work, set } = ui(), had = work.find(w => same(w, app, item));
  set({ tab: idOfWork({ app, item }),
    work: had ? title ? work.map(w => w === had ? { ...w, title } : w) : work : [...work, { app, item, title: title ?? labelOf(app), space: spaceNow() }] });
}
/** An app from its icon: its tab used last, or its first page when none is open. */
export function openApp(app: string) {
  const mine = workNow().filter(w => w.app === app).map(idOfWork), last = visited.findLast(t => mine.includes(t)) ?? mine.at(-1);
  if (last) ui().set({ tab: last }); else openWork(app);
}
export function closeWork(id: string) {
  const { app, item } = parts(id), list = workNow().map(idOfWork), at = list.indexOf(id), left = list.filter(x => x !== id);
  ui().set({ work: ui().work.filter(w => !same(w, app, item)),
    ...(ui().tab === id ? { tab: visited.findLast(t => t !== id && (left.includes(t) || TABS.some(x => x.id === t))) ?? left[Math.min(at, left.length - 1)] ?? 'gallery' } : {}) });
}
export const renameWork = (id: string, title: string) => {
  const { app, item } = parts(id), { work, set } = ui();
  if (title && work.some(w => same(w, app, item) && w.title !== title)) set({ work: work.map(w => same(w, app, item) ? { ...w, title } : w) });
};
/** A tab goes on to something else of its app: it is that one's now. When that one has a tab already, this one is closed for it. */
export function turnWork(id: string, item: string, title?: string) {
  const { app, item: was } = parts(id), { work, set } = ui();
  const next = { app, item, title: title ?? labelOf(app), space: spaceNow() };
  set({ tab: idOfWork(next), work: work.some(w => same(w, app, item)) ? work.filter(w => !same(w, app, was)) : work.map(w => same(w, app, was) ? next : w) });
}
/** The tabs of the page in the order they were last used, the newest last (this visit). */
let visited: string[] = [];

// The page went to a work tab that is not in the bar: by Back, by its address, or a tab closed since. Back within one
// tab (between a project and the list it was opened from) turns that tab; anything else opens a tab.
// (from when the page is there: App.tsx)
export function watchWork() {
  visited = [ui().tab];
  return useUi.subscribe((s, was) => {
    if (s.tab === was.tab) return;
    visited = [...visited.filter(t => t !== s.tab), s.tab].slice(-50);
    settle(was.tab);
  });
}
export function settle(from?: string) {
  const at = workOf(ui().tab);
  if (!at || ui().work.some(w => same(w, at.app.id, at.item))) return;
  const before = from ? workOf(from) : null, next = { app: at.app.id, item: at.item, title: at.app.label, space: spaceNow() };
  const { work, set } = ui(), turned = before?.app.id === at.app.id && (!before.item || !at.item) && work.some(w => same(w, before.app.id, before.item));
  set({ work: turned ? work.map(w => same(w, before.app.id, before.item) ? next : w) : [...work, next] });
}
