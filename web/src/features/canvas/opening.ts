// A large workflow opens at once and fills in: the view is set from the workflow's own geometry, every node is
// there from the first moment as a plain box of its size, and the nodes are drawn in batches, the ones nearest
// the middle of the view first. Drawn all together and hidden until each was measured, hundreds of nodes kept
// the page busy for a minute or more with nothing to see.
import { wh, xy, type Workflow } from './doc';

export const LARGE = 120;  // nodes: a workflow with more is drawn in batches
export const BATCH = 30;   // nodes drawn between two paints

export type Box = { x: number; y: number; width: number; height: number };

/** The box that holds every node and group of a workflow, as the file places them. null: nothing in it. */
export function bounds(wf: Workflow): Box | null {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  const take = (x: number, y: number, w: number, h: number) => { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x + w); y1 = Math.max(y1, y + h); };
  for (const n of wf.nodes) { const [x, y] = xy(n.pos), [w, h] = wh(n.size); take(x, y, w, h); }
  for (const g of wf.groups ?? []) { const [x, y, w, h] = g.bounding; take(x, y, w, h); }
  return Number.isFinite(x0) ? { x: x0, y: y0, width: x1 - x0, height: y1 - y0 } : null;
}

/** The nodes' ids in the order they are drawn: nearest a point of the canvas first (the middle of what is seen). */
export function nearest(wf: Workflow, at: [number, number]): number[] {
  const far = (n: Workflow['nodes'][number]) => { const [x, y] = xy(n.pos), [w, h] = wh(n.size); return Math.hypot(x + w / 2 - at[0], y + h / 2 - at[1]); };
  return wf.nodes.map(n => [n.id, far(n)] as const).sort((a, b) => a[1] - b[1]).map(([id]) => id);
}
