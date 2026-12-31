// What the app shows and how, remembered between visits: the tab, the gallery's filters and view,
// the panels' sizes, what is open.
import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';
import { calmStorage } from '../lib/storage';
import { AXES, MAX_AXES } from '../lib/compare';
import { perUser } from './kept';

/** A tab's id (app/tabs.ts has them). */
export type Tab = string;
export type Mode = 'gallery' | 'compare';
export type Filters = Record<string, string[]>;
export type Params = Record<string, string>;
export interface Axes { x: string[]; y: string[]; z?: string[] }

/** Something open in a work tab (app/work.ts): of which app, what, its name, and the space it is in. */
export interface OpenWork { app: string; item: string; title: string; space: number | null }

export interface UiState {
  tab: Tab;
  work: OpenWork[];         // the work tabs open, in the bar's order
  tabIn: Record<string, Tab>;  // the tab each space was left on (by its id): where the page is again when you come back to it
  gtab: string;             // the gallery's open tab (features/gallery/tabs.ts): what follows, down to the view, is that tab's
  // the gallery's filters (sidebar): the values picked per attribute (f, by its key), the other values attributes'
  // filters read (p: seed ranges, all or any tags, whose stars, which images, made between two days...), the search
  f: Filters; p: Params; q: string;
  // the gallery's view
  mode: Mode; x: string[]; y: string[];
  z: string[];              // the fields that vary a picture (CFG, steps...): their images stack into one card
  layer: string | null;     // one Z value shown of every stack (the gallery's layers), or null: the stacks as they are
  axes: Record<string, Axes>;                     // compare axes per prompt hash; '' for All and prompts never set
  group: string;                                  // gallery: group by this field ('' none)
  focus: { gallery: string; compare: string | null }; // one exact prompt per mode ('' all; null: not picked yet)
  sort: string; desc: boolean; thumb: number;   // sort: an attribute's key (made: when generated), or custom; desc: falling
  across: number; arranging: boolean;            // a phone: cards across (its card size); the arranging tools shown
  // the Custom sort, as last arranged here, per arrangement (the rows' fields, the columns' fields): the rows' ids
  // (as the server names them), the columns' values; what is not in a list comes after it
  rowOrder: Record<string, string[]>; colOrder: Record<string, string[]>;
  preview: '' | 'open' | 'closed';  // the live preview's box, as you left it (kept over a reload): '' never touched: it opens by itself when your tasks run
  like: Like | null;        // "Similar" is open: the gallery lists the images like one, and nothing else (features/similar)
  // panels
  side: number; dw: number; mw: number; pvw: number;
  dh: number;  // a phone: the side panel's picture, in % of the screen's height
  logh: number;  // the bottom panel (the logs), in % of the window's height
  openRunning: Record<string, boolean>;           // the Queue's running jobs opened or closed by hand, by card
  openCats: string[]; openGroups: string[]; openPromptGroups: string[];
  shutDetail: string[];                           // side panel groups closed
  modelsTab: 'denoisers' | 'loras' | 'others' | 'folders';
  tool: string;                                   // the Tools tab's tool
  doc: string;                                    // Help's page, and a heading in it: guide/install#the-gpu
  docq: string;                                   // Help's search
  qq: string; qgroup: string; qsort: string; qdesc: boolean;
  toolq: string;                                  // the Tools tab's search: the open tool's list narrowed to it
  stay: boolean;                                  // keys and the mouse stay in ComfyShelf (features/shell/stay.ts)
  enhUpscale: boolean; enhKeep: boolean;          // Enhance's window: Upscale and Keep the originals, as last chosen
  shift: 'block' | 'line';                        // what Shift+click selects in the gallery: the rectangle of cells between the two, or every cell from one to the other in reading order
  set: (p: Partial<UiState>) => void;
}

/** The images like one (id), by a measure (by), at least this close (cut, 0-100; null: the user's setting for the
 *  measure), in an order of their own (the closest first, unless another is picked). */
export interface Like { id: number; by: string; cut: number | null; sort: string; desc: boolean }

const LEGACY = ['meta', 'starsby', 'seeds', 'made', 'tagmode'];

// a field: one of AXES, or an attribute's id (kept even before the attributes are loaded; one gone shows as none)
const FIELD = /^[a-z][a-z0-9_]*$/;
const axList = (v: unknown): string[] => [...new Set(Array.isArray(v) ? v : v ? [v] : [])]
  .filter(a => typeof a === 'string' && (AXES.some(([x]) => x === a) || FIELD.test(a))).slice(0, MAX_AXES) as string[];

export const useUi = create<UiState>()(persist(set => ({
  tab: 'start', work: [], tabIn: {}, gtab: '1', enhUpscale: false, enhKeep: false,
  f: {}, p: { meta: 'with' }, q: '',
  mode: 'gallery', x: ['model'], y: ['seed'], z: [], layer: null, axes: {}, group: '', focus: { gallery: '', compare: null },
  sort: 'made', desc: true, thumb: 200, across: 2, arranging: false, like: null, preview: '', rowOrder: {}, colOrder: {},
  side: 300, dw: 980, mw: 340, pvw: 300, dh: 50, logh: 50, openRunning: {},
  openCats: [], openGroups: [], openPromptGroups: [], shutDetail: ['file'],
  modelsTab: 'denoisers', tool: '', doc: '', docq: '',
  qq: '', qgroup: '', qsort: '', qdesc: false, toolq: '',
  stay: true, shift: 'block',
  set: p => set(p),
}), {
  name: 'comfyshelf',
  storage: createJSONStorage(() => calmStorage()),
  partialize: ({ set: _, ...s }) => s,
  merge: (saved, cur) => {
    const old = (saved ?? {}) as Partial<UiState> & Record<string, unknown>;
    const s = { ...cur, ...old };
    for (const k of LEGACY) if (typeof old[k] === 'string') { s.p = { ...s.p, [k]: old[k] as string }; delete (s as Record<string, unknown>)[k]; }  // kept by an earlier version, beside f
    if (s.p.like || s.p.likeby || s.p.likecut) { const { like: _a, likeby: _b, likecut: _c, ...rest } = s.p; s.p = rest; }  // Similar, while it was one of the filters
    if (old.tab === 'editor' && typeof old.edit === 'string' && old.edit) s.tab = `editor/${old.edit}`;  // the video editor's project, before work tabs
    delete (s as Record<string, unknown>).edit;
    s.x = axList(s.x); if (!s.x.length) s.x = ['model'];
    s.y = axList(s.y).filter(a => !s.x.includes(a));
    if (s.sort === 'new' || s.sort === 'old') { s.desc = s.sort === 'new'; s.sort = 'made'; }
    if (s.p.meta === 'trash') s.p = { ...s.p, meta: '', kept: '0', trashed: '1', queued: '' };  // the Trash view, before Kept, Queued and Trashed were switches  // newest and oldest, before the direction was its own
    return s;
  },
}));
perUser(useUi, 'comfyshelf');  // each user's own on a shared browser

export const ui = () => useUi.getState();
export const focusOf = (s: Pick<UiState, 'focus' | 'mode'>) => s.focus[s.mode];

const GRID = '#grid';  // where the Grid keeps what it stacks by (a key no prompt has)

/** Each view has its own: the Grid, what it stacks by; the Matrix, its axes and what it stacks by, kept per prompt
 * (All, and a prompt never set, use the general ones). */
export function axesFor(s: Pick<UiState, 'axes' | 'x' | 'y' | 'z'>, mode: Mode, focus: string | null): Axes {
  if (mode !== 'compare') return { x: s.x, y: s.y, z: axList((s.axes[GRID] ?? s.axes[''])?.z ?? []) };  // (before the views had their own: the shared one, once)
  const a = s.axes[focus || ''] || s.axes[''] || { x: s.x, y: s.y, z: [] };
  const x0 = axList(a.x), all = axList(a.z ?? []);
  const [x, y] = x0.length ? [x0, axList(a.y).filter(v => !x0.includes(v))] : [s.x, s.y];
  return { x, y, z: unstacked(all, x, y) };
}

/** In Compare, a field on the grid (X or Y) cannot also stack: its images already sit in different cells. */
const unstacked = (z: string[], x: string[], y: string[]) => z.filter(f => !x.includes(f) && !y.includes(f));

/** Switch mode or focused prompt, taking that prompt's own compare axes. */
export function focusOn(p: { mode?: Mode; focus?: string | null }) {
  const s = ui(), mode = p.mode ?? s.mode;
  const focus = { ...s.focus, ...('focus' in p ? { [mode]: p.focus } : {}) };
  s.set({ mode, focus, layer: null, ...axesFor(s, mode, focus[mode]) });
}

/** Change the compare axes, and Z (kept for the prompt in focus, or for All). */
export function setAxes(x: string[], y: string[], z = ui().z) {
  const s = ui(), key = s.mode === 'compare' ? s.focus.compare || '' : GRID;
  if (s.mode === 'compare') z = unstacked(z, x, y);
  s.set({ x, y, z, layer: null, axes: { ...s.axes, [key]: { x, y, z } } });
}

/** The sidebar's filters as query parameters (not the focused prompt). */
/** The any/all switches' names in the address, each with the filter it reads (an attribute an image has several of:
 *  features/attributes/api.ts fills this in when the attributes load). */
export const matchModes = new Map<string, string>();

/** The filters as query parameters. An any/all switch is left out while its filter has fewer than two values picked:
 *  it changes nothing then, so turning it does not read the gallery again. */
export function filterQuery(s: Pick<UiState, 'f' | 'q' | 'p'>) {
  const p = Object.fromEntries(Object.entries(s.p).filter(([k]) => !matchModes.has(k) || (s.f[matchModes.get(k)!]?.length ?? 0) > 1));
  return { ...s.f, ...p, q: s.q };
}

/** What the gallery lists, as query parameters: its filters, the focused prompt and its order. While "Similar" is
 *  open: the images like one, in that view's own order, and none of the filters. Everything that reads or acts on
 *  "what is shown" (the pages, Select all, a batch for everything shown) asks this, so they agree. */
export function listQuery(s: Pick<UiState, 'f' | 'q' | 'p' | 'like' | 'focus' | 'mode' | 'sort' | 'desc'>) {
  if (s.like) return { like: String(s.like.id), likeby: s.like.by, ...(s.like.cut == null ? {} : { likecut: String(s.like.cut) }), focus: '', sort: s.like.sort, desc: s.like.desc };
  return { ...filterQuery(s), focus: s.focus[s.mode] || '', sort: s.sort, desc: s.desc };
}

/** What makes a list another list: what is listed, the view, and the rows it is paged by. The gallery starts at its
 *  first page when this changes; a gallery tab opened again is known by it (features/gallery/tabPages.ts). */
export function listSig(s: Pick<UiState, 'f' | 'q' | 'p' | 'like' | 'focus' | 'mode' | 'sort' | 'desc' | 'x' | 'group'>) {
  const rows = (s.mode === 'compare' ? s.x : s.group ? [s.group] : []).join(',');
  return JSON.stringify([listQuery(s), s.mode, rows]);
}

/** One of the values attributes' filters read (p): a seed range, all or any... */
export const useParam = (name: string, dflt = '') => useUi(u => u.p[name] ?? dflt);
export const setParam = (name: string, v: string) => { const s = ui(); s.set({ p: { ...s.p, [name]: v } }); };
