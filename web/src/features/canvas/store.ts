// The canvas's state: the workflow open (kept between visits), its name, unsaved changes, the graph shown (the
// workflow, or a subgraph inside it: a path of instance ids), what is selected, and the last run (each node's
// state, its images).
import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import type { components } from '../../api/schema';
import { empty, floor, type Workflow } from './doc';
import { graphAt, highest, withGraph } from './subgraph';

export type CanvasRun = components['schemas']['CanvasRun'];

export interface CanvasState {
  wf: Workflow;
  name: string | null;      // its path in the engine's workflows folder; null: never saved there
  dirty: boolean;
  opened: number;           // counts openings: the view fits a newly opened workflow
  path: number[];           // the subgraph shown: instance ids from the workflow down ([]: the workflow)
  picked: number[];         // selected node ids (in the graph shown)
  run: { pid: string; state: CanvasRun | null } | null;
  search: { x: number; y: number; from?: { node: number; slot: number; type: string } } | null;  // adding a node
  templates: boolean;       // the templates window is open
  needs: number;            // counts openings that should offer what's missing at once (a template)
  count: number;            // runs per Run
  past: Workflow[]; future: Workflow[];  // undo, redo
  set: (p: Partial<CanvasState>) => void;
}

export const useCanvas = create<CanvasState>()(persist(set => ({
  wf: empty(), name: null, dirty: false, opened: 0, path: [], picked: [], run: null, search: null, templates: false, needs: 0, count: 1, past: [], future: [],
  set: p => set(p),
}), {
  name: 'comfyshelf-canvas',
  partialize: ({ wf, name, dirty, path, count }) => ({ wf, name, dirty, path, count }),
}));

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
