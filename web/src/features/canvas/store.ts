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
  set: (p: Partial<CanvasState>) => void;
}

export const useCanvas = create<CanvasState>()(persist(set => ({
  wf: empty(), name: null, dirty: false, opened: 0, picked: [], run: null, search: null,
  set: p => set(p),
}), {
  name: 'comfyshelf-canvas',
  partialize: ({ wf, name, dirty }) => ({ wf, name, dirty }),
}));

export const canvas = () => useCanvas.getState();

/** An edit to the open workflow. */
export function edit(fn: (wf: Workflow) => Workflow) {
  const s = canvas();
  s.set({ wf: fn(s.wf), dirty: true });
}
