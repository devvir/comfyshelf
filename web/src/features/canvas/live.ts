// What the canvas and its toolbar share while the tab is open: the view's own actions, the last place of the mouse,
// and a few small helpers both use.
import { useReactFlow } from '@xyflow/react';
import { freshCanvasNodes } from '../../api/queries';
import { toast, toastError } from '../../ui';
import { canvas } from './store';
import s from './Canvas.module.css';

/** Set by whichever part has them, read by the other: the view (Alt+=, Alt+-, "."), Ctrl+G (the toolbar knows the
 * boxes), and where pasting puts nodes (the last place the mouse was on the canvas). */
export const live = {
  view: null as { zoom: (by: 1 | -1) => void; fit: () => void } | null,
  groupKey: null as (() => void) | null,
  center: null as (() => [number, number]) | null,  // the middle of what is shown, where a node goes when the mouse has not been there
  remove: null as (() => false | void) | null,       // the selected nodes and links deleted
  pointer: null as [number, number] | null,
};

export const boxOf = (rf: ReturnType<typeof useReactFlow>) => (id: number): [number, number, number, number] | null => {
  const n = rf.getNode(String(id));
  return n ? [n.position.x, n.position.y, n.measured?.width ?? 300, n.measured?.height ?? 100] : null;
};
export const reloadNodes = () => { void freshCanvasNodes().then(() => toast('Nodes reloaded'), toastError); };
/** The canvas toolbar's switches (ComfyUI's): hand or select, the minimap, the links. */
export const setView = (p: Partial<ReturnType<typeof canvas>['view']>) => canvas().set({ view: { ...canvas().view, ...p } });  // Ctrl+G, set by the toolbar (which knows the boxes)

export const viewCenter = () => { const el = document.querySelector<HTMLElement>(`.${s.flow}`), r = el?.getBoundingClientRect(); return r ? { x: r.left + r.width / 3, y: r.top + r.height / 3 } : { x: 300, y: 200 }; };

export const center = (el: HTMLElement | null) => { const r = el?.getBoundingClientRect(); return r ? { x: r.left + r.width / 2, y: r.top + r.height / 3 } : { x: 300, y: 200 }; };
export const addNodeAt = (p: { x: number; y: number }) => canvas().set({ search: { x: p.x, y: p.y } });
