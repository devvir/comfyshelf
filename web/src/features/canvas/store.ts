// The canvas's state: the workflow open (kept between visits), its name, unsaved changes, what is selected,
// and the last run (each node's state, its images).
import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import type { components } from '../../api/schema';
import { empty, type Workflow } from './doc';

export type CanvasRun = components['schemas']['CanvasRun'];

export interface CanvasState {
  wf: Workflow;
  name: string | null;      // its path in the engine's workflows folder; null: never saved there
  dirty: boolean;
  opened: number;           // counts openings: the view fits a newly opened workflow
  picked: number[];         // selected node ids
  run: { pid: string; state: CanvasRun | null } | null;
  search: { x: number; y: number; from?: { node: number; slot: number; type: string } } | null;  // adding a node
  past: Workflow[]; future: Workflow[];  // undo, redo
  set: (p: Partial<CanvasState>) => void;
}

export const useCanvas = create<CanvasState>()(persist(set => ({
  wf: empty(), name: null, dirty: false, opened: 0, picked: [], run: null, search: null, past: [], future: [],
  set: p => set(p),
}), {
  name: 'comfyshelf-canvas',
  partialize: ({ wf, name, dirty }) => ({ wf, name, dirty }),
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

/** An edit to the open workflow. */
export const edit = (fn: (wf: Workflow) => Workflow, key = '') => commit(fn(canvas().wf), key);

export function undo() {
  const s = canvas(), prev = s.past.at(-1);
  if (!prev) return;
  lastKey = '';
  s.set({ wf: prev, past: s.past.slice(0, -1), future: [s.wf, ...s.future], dirty: true });
}

export function redo() {
  const s = canvas(), next = s.future[0];
  if (!next) return;
  lastKey = '';
  s.set({ wf: next, future: s.future.slice(1), past: [...s.past, s.wf], dirty: true });
}
