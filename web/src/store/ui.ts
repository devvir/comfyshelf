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

export interface UiState {
  tab: Tab;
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
  sort: string; desc: boolean; thumb: number;   // sort: an attribute's key (made: when generated); desc: falling
  // panels
  side: number; dw: number; mw: number; pvw: number;
  dh: number;  // a phone: the side panel's picture, in % of the screen's height
  openCats: string[]; openGroups: string[]; openPromptGroups: string[];
  shutDetail: string[];                           // side panel groups closed
  modelsTab: 'denoisers' | 'loras' | 'others';
  tool: string;                                   // the Tools tab's tool
  qq: string; qgroup: string; qsort: string; qdesc: boolean;
  toolq: string;                                  // the Tools tab's search: the open tool's list narrowed to it
  stay: boolean;                                  // keys and the mouse stay in ComfyShelf (features/shell/stay.ts)
  shift: 'block' | 'line';                        // what Shift+click selects in the gallery: the rectangle of cells between the two, or every cell from one to the other in reading order
  set: (p: Partial<UiState>) => void;
}

const LEGACY = ['meta', 'starsby', 'seeds', 'made', 'tagmode'];

// a field: one of AXES, or an attribute's id (kept even before the attributes are loaded; one gone shows as none)
const FIELD = /^[a-z][a-z0-9_]*$/;
const axList = (v: unknown): string[] => [...new Set(Array.isArray(v) ? v : v ? [v] : [])]
  .filter(a => typeof a === 'string' && (AXES.some(([x]) => x === a) || FIELD.test(a))).slice(0, MAX_AXES) as string[];

export const useUi = create<UiState>()(persist(set => ({
  tab: 'start',
  f: {}, p: { meta: 'with', tagmode: 'all' }, q: '',
  mode: 'gallery', x: ['model'], y: ['seed'], z: [], layer: null, axes: {}, group: '', focus: { gallery: '', compare: null },
  sort: 'made', desc: true, thumb: 200,
  side: 300, dw: 980, mw: 340, pvw: 300, dh: 50,
  openCats: [], openGroups: [], openPromptGroups: [], shutDetail: ['file'],
  modelsTab: 'denoisers', tool: '',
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
    s.x = axList(s.x); if (!s.x.length) s.x = ['model'];
    s.y = axList(s.y).filter(a => !s.x.includes(a));
    if (s.sort === 'new' || s.sort === 'old') { s.desc = s.sort === 'new'; s.sort = 'made'; }  // newest and oldest, before the direction was its own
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
export function filterQuery(s: Pick<UiState, 'f' | 'q' | 'p'>) {
  return { ...s.f, ...s.p, q: s.q };
}

/** One of the values attributes' filters read (p): a seed range, all or any... */
export const useParam = (name: string, dflt = '') => useUi(u => u.p[name] ?? dflt);
export const setParam = (name: string, v: string) => { const s = ui(); s.set({ p: { ...s.p, [name]: v } }); };
