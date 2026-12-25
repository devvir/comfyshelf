// The canvas's state: the workflows open, one per tab (kept between visits). The active tab's fields are the
// state's own (wf, name, dirty...: everything reads them as the canvas); the other tabs wait in `others`, and
// switching swaps one in. A tab: its workflow, its name, unsaved changes, the graph shown (the workflow, or a
// subgraph inside it: a path of instance ids), what is selected, the last run (each node's state, its images),
// and its undo history.
import { create } from 'zustand';
import { createJSONStorage, persist } from 'zustand/middleware';
import { calmStorage } from '../../lib/storage';
import type { components } from '../../api/schema';
import { empty, floor, type Workflow } from './doc';
import { graphAt, highest, withGraph } from './subgraph';
import type { From, To } from './adding';
import { perUser } from '../../store/kept';

export type CanvasRun = components['schemas']['CanvasRun'];

/** What a tab keeps while another is active. */
export interface TabState {
  id: number;
  wf: Workflow;
  name: string | null;
  dirty: boolean;
  path: number[];
  picked: number[];
  run: { pid: string; state: CanvasRun | null; at?: number; of?: number } | null;  // at, of: this run of a batch (1-based), how many
  past: Workflow[]; future: Workflow[];
  views: Views;
}

/** Where the view was, by the graph shown (viewKey of its path): showing that graph again goes back there. */
export type Views = Record<string, { x: number; y: number; zoom: number }>;
export const viewKey = (path: number[]) => path.join('/');

export interface CanvasState {
  id: number;               // the active tab's
  others: TabState[];       // the other tabs, in strip order (before: those left of the active one; see tabsOrder)
  order: number[];          // every tab's id, in strip order (the active one included)
  wf: Workflow;
  name: string | null;      // its path in the engine's workflows folder; null: never saved there
  dirty: boolean;
  opened: number;           // counts openings: the view fits a newly opened workflow
  path: number[];           // the subgraph shown: instance ids from the workflow down ([]: the workflow)
  picked: number[];         // selected node ids (in the graph shown)
  run: { pid: string; state: CanvasRun | null; at?: number; of?: number } | null;  // at, of: this run of a batch (1-based), how many
  search: { x: number; y: number; from?: From; to?: To } | null;  // adding a node
  templates: boolean;       // the templates window is open
  needs: number;            // counts openings that should offer what's missing at once (a template)
  count: number;            // runs per Run
  past: Workflow[]; future: Workflow[];  // undo, redo
  views: Views;             // where the view was in each graph shown (not undoable, not a change to the workflow)
  view: { minimap: boolean; links: boolean; hand: boolean };  // as ComfyUI's canvas toolbar: shown or hidden; hand: only panning
  set: (p: Partial<CanvasState>) => void;
}

/** Nodes are being dragged: what floats over them (the selection's toolbox) is out of the way meanwhile. */
export const useDragging = create(() => ({ on: false }));

export const useCanvas = create<CanvasState>()(persist(set => ({
  id: 1, others: [], order: [1],
  wf: empty(), name: null, dirty: false, opened: 0, path: [], picked: [], run: null, search: null, templates: false, needs: 0, count: 1, past: [], future: [], views: {}, view: { minimap: true, links: true, hand: false },
  set: p => set(p),
}), {
  name: 'comfyshelf-canvas',
  storage: createJSONStorage(() => calmStorage(500)),
  version: 2,
  partialize: ({ id, others, order, wf, name, dirty, path, count, view, views }) => ({ id, others: others.map(t => ({ ...t, past: [], future: [], run: null })), order, wf, name, dirty, path, count, view, views }),
  migrate: (st: unknown) => ({ id: 1, others: [] as TabState[], order: [1], ...(st as object) }) as Partial<CanvasState>,
}));
perUser(useCanvas, 'comfyshelf-canvas');  // each user's own on a shared browser

export const canvas = () => useCanvas.getState();

const HISTORY = 100;
let lastKey = '', lastAt = 0;

/** A new state of the open workflow, undoable. key: edits with the same key in a row (typing in one field)
 * are undone as one. */
export function commit(wf: Workflow, key = '', extra: Partial<CanvasState> = {}) {
  const s = canvas(), now = Date.now();
  if (wf === s.wf) return;
  const merge = key && key === lastKey && now - lastAt < 1500;
  lastKey = key; lastAt = now;
  s.set({ wf, dirty: true, past: merge ? s.past : [...s.past.slice(1 - HISTORY), s.wf], future: [], ...extra });
}

/** The graph shown (the workflow, or the subgraph entered). */
export const graph = (): Workflow => graphAt(canvas().wf, canvas().path) ?? canvas().wf;
export const useGraph = (): Workflow => useCanvas(c => graphAt(c.wf, c.path) ?? c.wf);

/** A change to the graph shown, undoable (new ids above any in the workflow). */
export function edit(fn: (g: Workflow) => Workflow, key = '') { commitGraph(fn(prepared()), key); }
export function commitGraph(g: Workflow, key = '', extra: Partial<CanvasState> = {}) {
  const { wf, path } = canvas();
  commit(withGraph(wf, path, g), key, extra);
}
/** The graph shown, with the id floors set from the whole workflow. */
export function prepared(): Workflow {
  Object.assign(floor, highest(canvas().wf));
  return graph();
}

export function undo() {
  const s = canvas(), prev = s.past.at(-1);
  if (!prev) return;
  lastKey = '';
  s.set({ wf: prev, past: s.past.slice(0, -1), future: [s.wf, ...s.future], dirty: true, ...(graphAt(prev, s.path) ? {} : { path: [] }) });
}

export function redo() {
  const s = canvas(), next = s.future[0];
  if (!next) return;
  lastKey = '';
  s.set({ wf: next, future: s.future.slice(1), past: [...s.past, s.wf], dirty: true, ...(graphAt(next, s.path) ? {} : { path: [] }) });
}

// ---------------------------------------------------------------- tabs
const fields = (s: CanvasState): TabState => ({ id: s.id, wf: s.wf, name: s.name, dirty: s.dirty, path: s.path, picked: s.picked, run: s.run, past: s.past, future: s.future, views: s.views });
const blank = (id: number): TabState => ({ id, wf: empty(), name: null, dirty: false, path: [], picked: [], run: null, past: [], future: [], views: {} });
const nextId = (s: CanvasState) => Math.max(0, ...s.order) + 1;

/** Every tab in strip order: the active one and the others. */
/** The tabs, in order; redrawn when one's name or unsaved state changes (a save renames the shown tab at once). */
export const useTabs = (): TabState[] => {
  useCanvas(s => JSON.stringify([s.order, s.id, s.name, s.dirty, s.others.map(t => [t.id, t.name, t.dirty])]));
  const s = canvas();
  return s.order.map(id => id === s.id ? fields(s) : s.others.find(t => t.id === id)!).filter(Boolean);
};

/** The tabs in another order. */
export const orderTabs = (order: number[]) => canvas().set({ order });

/** Another tab shown (its fields swapped in; the active one kept in others). */
export function switchTab(id: number) {
  const s = canvas();
  if (id === s.id) return;
  const to = s.others.find(t => t.id === id);
  if (!to) return;
  s.set({ ...to, views: to.views ?? {}, others: [...s.others.filter(t => t.id !== id), fields(s)], opened: s.opened + 1, search: null });
}

/** A new tab with this workflow, shown; the active tab kept. An empty, untouched active tab is reused instead. */
export function openInTab(wf: Workflow, name: string | null) {
  const s = canvas();
  const reuse = !s.dirty && !s.name && s.wf.nodes.length === 0;
  const id = reuse ? s.id : nextId(s);
  s.set({ ...blank(id), wf, name, opened: s.opened + 1, search: null,
    others: reuse ? s.others : [...s.others, fields(s)], order: reuse ? s.order : [...s.order, id] });
}

/** A tab closed; the one before it (or after) shown. The last tab closed leaves an empty one. */
export function closeTab(id: number) {
  const s = canvas();
  const order = s.order.filter(x => x !== id);
  if (id !== s.id) { s.set({ others: s.others.filter(t => t.id !== id), order }); return; }
  const i = s.order.indexOf(id), nextTo = order[Math.max(0, i - 1)];
  const to = s.others.find(t => t.id === nextTo);
  if (!to) { s.set({ ...blank(id), order: [id], others: [], opened: s.opened + 1 }); return; }
  s.set({ ...to, views: to.views ?? {}, others: s.others.filter(t => t.id !== nextTo), order, opened: s.opened + 1, search: null });
}
