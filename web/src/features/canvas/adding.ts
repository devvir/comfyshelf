// Adding nodes: one of a type at a place (from the search, a menu), wired to a link that was dropped there; the
// node types as menus by category, as ComfyUI's Add node.
import type { MenuEntry } from '../../ui';
import { add, connect, fits, floor, inputSpecs, specType, type CanvasWidget, type NodeDef } from './doc';
import { definitions, place } from './subgraph';
import { canvas, commitGraph, prepared } from './store';

export const VIRTUAL: NodeDef[] = [
  { name: 'Note', display_name: 'Note', category: 'utils' },
  { name: 'Reroute', display_name: 'Reroute', category: 'utils' },
];

export type From = { node: number; slot: number; type: string };
/** An input a new node feeds: the node, the input's name, its type, the node's definition. */
export type To = { node: number; input: string; type: string; def?: NodeDef };

/** A node of this type at this place (selected), its first fitting input wired to `from`, or its first fitting
 *  output wired into `to`, when given. */
export function addNode(d: NodeDef, at: { x: number; y: number; from?: From; to?: To }, widgets: Record<string, CanvasWidget[]>) {
  const g = prepared(), pos: [number, number] = [at.x, at.y], sub = definitions(canvas().wf).get(d.name);
  const [next, id] = sub ? place(g, sub, pos, Math.max(floor.node, ...g.nodes.map(n => n.id)) + 1)
    : d.name === 'Reroute' ? add(g, d.name, { name: 'Reroute', output: ['*'], input: { required: { '': ['*'] } } }, [], pos)
    : add(g, d.name, d, widgets[d.name] ?? [], pos);
  let out = next;
  if (d.name === 'Note') out = { ...out, nodes: out.nodes.map(n => n.id === id ? { ...n, inputs: [], outputs: [], widgets_values: [''] } : n) };
  if (at.from) {
    const target = d.name === 'Reroute' ? '' : inputSpecs(d).find(([, sp]) => fits(specType(sp), at.from!.type))?.[0];
    if (target != null) out = connect(out, at.from.node, at.from.slot, id, target, d.name === 'Reroute' || sub ? undefined : d);
  }
  if (at.to) {
    const k = (out.nodes.find(n => n.id === id)?.outputs ?? []).findIndex(o => fits(o.type, at.to!.type));
    if (k >= 0) out = connect(out, id, k, at.to.node, at.to.input, at.to.def);
  }
  commitGraph(out, '', { picked: [id] });
}

const byName = (a: string, b: string) => a.localeCompare(b, undefined, { sensitivity: 'base' });

/** The node types as nested menus by category ("loaders/video" is loaders, then video), each adding one at `at`. */
export function addMenu(defs: NodeDef[], at: { x: number; y: number }, widgets: Record<string, CanvasWidget[]>, under = ''): MenuEntry[] {
  const folders = new Map<string, NodeDef[]>(), here: NodeDef[] = [];
  for (const d of defs) {
    const c = (d.category ?? '').replace(/^\/+|\/+$/g, '');
    const rest = under ? (c === under ? '' : c.startsWith(under + '/') ? c.slice(under.length + 1) : null) : c;
    if (rest == null) continue;
    if (!rest) here.push(d);
    else { const f = rest.split('/')[0]; folders.set(f, [...folders.get(f) ?? [], d]); }
  }
  return [
    ...[...folders.keys()].sort(byName).map(f => ({ label: f, sub: addMenu(folders.get(f)!, at, widgets, under ? `${under}/${f}` : f) })),
    ...here.sort((a, b) => byName(a.display_name ?? a.name, b.display_name ?? b.name))
      .map(d => ({ label: d.display_name ?? d.name, run: () => addNode(d, at, widgets) })),
  ];
}
