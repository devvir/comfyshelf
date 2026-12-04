// Subgraphs, as ComfyUI keeps them: definitions in the workflow (definitions.subgraphs), each a graph of its
// own with inputs and outputs (links from SUB_IN, to SUB_OUT), placed as instance nodes whose type is the
// definition's id. Here: finding the graph being edited (a path of instance ids), putting it back, adding and
// removing a subgraph's inputs and outputs (every instance follows), turning nodes into a subgraph and back.
import { inputSpecs, isWidget, linkOf, specType, SUB_IN, SUB_OUT, withLinks, xy, type CanvasWidget, type NodeDef, type SubIO, type WfLink, type WfNode, type Workflow } from './doc';

const uuid = () => crypto.randomUUID();

/** Every subgraph definition (nested ones too), by id. */
export function definitions(wf: Workflow): Map<string, Workflow> {
  const out = new Map<string, Workflow>();
  const walk = (g: Workflow) => { for (const d of g.definitions?.subgraphs ?? []) if (!out.has(d.id!)) { out.set(d.id!, d); walk(d); } };
  walk(wf);
  return out;
}

/** The graph a path of instance ids leads to (the workflow itself for []); null if the path is gone. */
export function graphAt(wf: Workflow, path: number[]): Workflow | null {
  const defs = definitions(wf);
  let g: Workflow | undefined = wf;
  for (const id of path) {
    const n: WfNode | undefined = g?.nodes.find(x => x.id === id);
    g = n ? defs.get(n.type) : undefined;
    if (!g) return null;
  }
  return g;
}

/** The workflow with a definition replaced (wherever it is kept). */
function putDef(wf: Workflow, def: Workflow): Workflow {
  const subs = wf.definitions?.subgraphs;
  if (!subs) return wf;
  return { ...wf, definitions: { ...wf.definitions, subgraphs: subs.map(d => d.id === def.id ? def : putDef(d, def)) } };
}

/** The workflow with the graph at a path replaced. */
export function withGraph(wf: Workflow, path: number[], g: Workflow): Workflow {
  return path.length ? putDef(wf, g) : g;
}

/** Every graph changed by fn: the workflow and each definition. */
function eachGraph(wf: Workflow, fn: (g: Workflow) => Workflow): Workflow {
  const mapDefs = (g: Workflow): Workflow => g.definitions?.subgraphs
    ? { ...g, definitions: { ...g.definitions, subgraphs: g.definitions.subgraphs.map(d => mapDefs(fn(d))) } } : g;
  return mapDefs(fn(wf));
}

/** The highest node and link ids anywhere in the workflow (new ones go above, so a subgraph's never clash). */
export function highest(wf: Workflow): { node: number; link: number } {
  let node = 0, link = 0;
  const walk = (g: Workflow) => {
    for (const n of g.nodes) node = Math.max(node, n.id);
    for (const l of g.links) link = Math.max(link, linkOf(l)[0]);
    node = Math.max(node, g.last_node_id ?? 0, Number((g.state as Record<string, number> | undefined)?.lastNodeId ?? 0));
    link = Math.max(link, g.last_link_id ?? 0, Number((g.state as Record<string, number> | undefined)?.lastLinkId ?? 0));
  };
  walk(wf);
  definitions(wf).forEach(walk);
  return { node, link };
}

/** Each node's link fields (and a subgraph's inputs' and outputs' linkIds) set from the graph's links. */
export function relink(g: Workflow): Workflow {
  const nodes = g.nodes.map(n => ({ ...n, inputs: n.inputs?.map(i => ({ ...i, link: null as number | null })), outputs: n.outputs?.map(o => ({ ...o, links: [] as number[] })) }));
  const by = new Map(nodes.map(n => [n.id, n]));
  const ins = g.inputs?.map(io => ({ ...io, linkIds: [] as number[] })), outs = g.outputs?.map(io => ({ ...io, linkIds: [] as number[] }));
  for (const [id, a, as, b, bs] of g.links.map(linkOf)) {
    if (a === SUB_IN) ins?.[as]?.linkIds!.push(id); else by.get(a)?.outputs?.[as]?.links?.push(id);
    if (b === SUB_OUT) outs?.[bs]?.linkIds!.push(id);
    else { const slot = by.get(b)?.inputs?.[bs]; if (slot) slot.link = id; }
  }
  return { ...g, nodes, ...(ins && { inputs: ins }), ...(outs && { outputs: outs }) };
}

// ---------------------------------------------------------------- instances
/** An instance of a definition, its sockets the subgraph's inputs and outputs. */
export function instance(wf: Workflow, def: Workflow, pos: [number, number], id: number): WfNode {
  return {
    id, type: def.id!, pos, size: [260, 40 + 24 * Math.max(def.inputs?.length ?? 0, def.outputs?.length ?? 0)], flags: {}, order: wf.nodes.length, mode: 0,
    inputs: (def.inputs ?? []).map(io => ({ name: io.name, type: io.type, link: null })),
    outputs: (def.outputs ?? []).map(io => ({ name: io.name, type: io.type, links: [] })),
    properties: {}, widgets_values: [],
  };
}

/** The value index of an instance's input (inputs with a widget keep their values in order), or -1. */
export const widgetIndex = (n: WfNode, input: number) => n.inputs?.[input]?.widget ? n.inputs.slice(0, input).filter(i => i.widget).length : -1;

/** The inner input a subgraph input feeds first: (node, input name), for its spec and current value. */
export function innerTarget(def: Workflow, k: number): { node: WfNode; input: string } | null {
  const l = def.links.map(linkOf).find(x => x[1] === SUB_IN && x[2] === k);
  const node = l && def.nodes.find(n => n.id === l[3]);
  const input = node?.inputs?.[l![4]]?.name;
  return node && input ? { node, input } : null;
}

/** A new input or output on a subgraph, added to every instance (an input that sets a widget inside gets a
 * widget on the instances, with value). Returns its index. */
export function addIO(wf: Workflow, defId: string, kind: 'inputs' | 'outputs', name: string, type: string, widget?: { value: unknown }): [Workflow, number] {
  const def = definitions(wf).get(defId)!, list = def[kind] ?? [];
  const taken = new Set(list.map(x => x.name));
  let unique = name, n = 1;
  while (taken.has(unique)) unique = `${name}_${n++}`;
  const k = list.length;
  let out = putDef(wf, { ...def, [kind]: [...list, { id: uuid(), name: unique, type, linkIds: [] }] });
  out = eachGraph(out, g => ({
    ...g, nodes: g.nodes.map(n => n.type !== defId ? n : kind === 'outputs'
      ? { ...n, outputs: [...(n.outputs ?? []), { name: unique, type, links: [] }] }
      : {
        ...n, inputs: [...(n.inputs ?? []), { name: unique, type, link: null, ...(widget && { widget: { name: unique } }) }],
        ...(widget && { widgets_values: [...(Array.isArray(n.widgets_values) ? n.widgets_values : []), widget.value] }),
      }),
  }));
  return [out, k];
}

/** A subgraph's input or output taken away, with its links inside and on every instance. */
export function removeIO(wf: Workflow, defId: string, kind: 'inputs' | 'outputs', k: number): Workflow {
  const def = definitions(wf).get(defId)!, io = kind === 'inputs' ? SUB_IN : SUB_OUT;
  const inner = def.links.map(linkOf).flatMap((l): WfLink[] => {
    const at = io === SUB_IN ? l[1] === SUB_IN && l[2] : l[3] === SUB_OUT && l[4];
    if (at === k) return [];
    if (typeof at === 'number' && at > k) return [io === SUB_IN ? [l[0], l[1], l[2] - 1, l[3], l[4], l[5]] : [l[0], l[1], l[2], l[3], l[4] - 1, l[5]]];
    return [l];
  });
  let out = putDef(wf, relink({ ...def, [kind]: (def[kind] ?? []).filter((_, i) => i !== k), links: withLinks(def, inner) }));
  out = eachGraph(out, g => {
    const ids = new Set(g.nodes.filter(n => n.type === defId).map(n => n.id));
    if (!ids.size) return g;
    const ls = g.links.map(linkOf).flatMap((l): WfLink[] => {
      if (kind === 'inputs' && ids.has(l[3])) return l[4] === k ? [] : [l[4] > k ? [l[0], l[1], l[2], l[3], l[4] - 1, l[5]] : l];
      if (kind === 'outputs' && ids.has(l[1])) return l[2] === k ? [] : [l[2] > k ? [l[0], l[1], l[2] - 1, l[3], l[4], l[5]] : l];
      return [l];
    });
    const nodes = g.nodes.map(n => {
      if (!ids.has(n.id)) return n;
      if (kind === 'outputs') return { ...n, outputs: n.outputs?.filter((_, i) => i !== k) };
      const wi = widgetIndex(n, k), values = Array.isArray(n.widgets_values) ? n.widgets_values.filter((_, i) => i !== wi) : n.widgets_values;
      return { ...n, inputs: n.inputs?.filter((_, i) => i !== k), widgets_values: values };
    });
    return relink({ ...g, nodes, links: withLinks(g, ls) });
  });
  return out;
}

export function renameIO(wf: Workflow, defId: string, kind: 'inputs' | 'outputs', k: number, name: string): Workflow {
  const def = definitions(wf).get(defId)!;
  return eachGraph(putDef(wf, { ...def, [kind]: def[kind]!.map((x, i) => i === k ? { ...x, name, label: undefined } : x) }), g => ({
    ...g, nodes: g.nodes.map(n => n.type !== defId ? n : kind === 'outputs'
      ? { ...n, outputs: n.outputs?.map((o, i) => i === k ? { ...o, name } : o) }
      : { ...n, inputs: n.inputs?.map((x, i) => i === k ? { ...x, name, ...(x.widget && { widget: { name } }) } : x) }),
  }));
}

// ---------------------------------------------------------------- nodes into a subgraph, and back
/** The selected nodes of the graph at path made a subgraph: their links across the selection's edge become
 * its inputs (one per source) and outputs (one per output used outside). Returns the instance's id. */
export function toSubgraph(wf: Workflow, path: number[], ids: number[]): [Workflow, number] | null {
  const g = graphAt(wf, path);
  if (!g || !ids.length) return null;
  const pick = new Set(ids), top = highest(wf);
  let link = top.link;
  const ls = g.links.map(linkOf), inside = (id: number) => pick.has(id);
  const nodes = g.nodes.filter(n => inside(n.id));
  const pos = nodes.map(n => xy(n.pos)), x0 = Math.min(...pos.map(p => p[0])), y0 = Math.min(...pos.map(p => p[1]));
  const x1 = Math.max(...nodes.map(n => xy(n.pos)[0] + 300));
  const inner: WfLink[] = [], outer: WfLink[] = [], inputs: SubIO[] = [], outputs: SubIO[] = [];
  const inBy = new Map<string, number>(), outBy = new Map<string, number>();
  const inst = Math.max(top.node, ...g.nodes.map(n => n.id)) + 1;
  for (const l of ls) {
    const a = inside(l[1]), b = inside(l[3]);
    if (a && b) inner.push(l);
    else if (b) {  // into the selection: a subgraph input per source
      const key = `${l[1]}:${l[2]}`;
      let k = inBy.get(key);
      if (k == null) {
        k = inputs.length;
        inBy.set(key, k);
        const name = g.nodes.find(n => n.id === l[3])?.inputs?.[l[4]]?.name ?? String(l[5]);
        inputs.push({ id: uuid(), name: unique(inputs, name), type: String(l[5]), linkIds: [] });
        outer.push([++link, l[1], l[2], inst, k, l[5]]);
      }
      inner.push([l[0], SUB_IN, k, l[3], l[4], l[5]]);
    } else if (a) {  // out of it: a subgraph output per output used
      const key = `${l[1]}:${l[2]}`;
      let k = outBy.get(key);
      if (k == null) {
        k = outputs.length;
        outBy.set(key, k);
        const name = g.nodes.find(n => n.id === l[1])?.outputs?.[l[2]]?.name ?? String(l[5]);
        outputs.push({ id: uuid(), name: unique(outputs, name), type: String(l[5]), linkIds: [] });
        inner.push([++link, l[1], l[2], SUB_OUT, k, l[5]]);
      }
      outer.push([l[0], inst, k, l[3], l[4], l[5]]);
    } else outer.push(l);
  }
  const def: Workflow = relink({
    id: uuid(), version: 1, revision: 0, name: 'New Subgraph', config: {}, extra: {}, groups: [], widgets: [],
    state: { lastGroupId: 0, lastNodeId: Math.max(...ids), lastLinkId: link, lastRerouteId: 0 },
    inputNode: { id: SUB_IN, bounding: [x0 - 200, y0, 120, 40 + 20 * inputs.length] },
    outputNode: { id: SUB_OUT, bounding: [x1 + 80, y0, 120, 40 + 20 * outputs.length] },
    inputs, outputs, nodes: structuredClone(nodes),
    links: inner.map(l => ({ id: l[0], origin_id: l[1], origin_slot: l[2], target_id: l[3], target_slot: l[4], type: l[5] })),
  });
  const node = instance(g, def, [x0, y0], inst);
  const next = relink({ ...g, nodes: [...g.nodes.filter(n => !inside(n.id)), node], links: withLinks(g, outer), last_node_id: Math.max(g.last_node_id ?? 0, inst) });
  const root = withGraph(wf, path, next);
  return [{ ...root, definitions: { ...root.definitions, subgraphs: [...(root.definitions?.subgraphs ?? []), def] } }, inst];
}

const unique = (list: SubIO[], name: string) => { let u = name, n = 1; while (list.some(x => x.name === u)) u = `${name}_${n++}`; return u; };

/** An instance replaced by its subgraph's nodes (the definition goes when nothing else uses it). widgetAt:
 * where a node keeps a widget's value (promoted values are put back there). Returns the new nodes' ids. */
export function unpack(wf: Workflow, path: number[], instId: number, widgetAt: (n: WfNode, name: string) => number): [Workflow, number[]] | null {
  const g = graphAt(wf, path), inst = g?.nodes.find(n => n.id === instId), def = inst && definitions(wf).get(inst.type);
  if (!g || !inst || !def) return null;
  const top = highest(wf);
  let link = top.link;
  const ids = new Map<number, number>(), [ix, iy] = xy(inst.pos);
  const x0 = Math.min(...def.nodes.map(n => xy(n.pos)[0])), y0 = Math.min(...def.nodes.map(n => xy(n.pos)[1]));
  const made = def.nodes.map((n0, i) => {
    const n = structuredClone(n0), [x, y] = xy(n.pos);
    ids.set(n0.id, n.id = top.node + 1 + i);
    n.pos = [ix + x - x0, iy + y - y0];
    return n;
  });
  const gl = g.links.map(linkOf), dl = def.links.map(linkOf), out: WfLink[] = gl.filter(l => l[1] !== instId && l[3] !== instId);
  for (const l of dl) if (l[1] !== SUB_IN && l[3] !== SUB_OUT) out.push([++link, ids.get(l[1])!, l[2], ids.get(l[3])!, l[4], l[5]]);
  (def.inputs ?? []).forEach((_, k) => {
    const src = gl.find(l => l[3] === instId && l[4] === k), wi = widgetIndex(inst, k);
    for (const l of dl.filter(x => x[1] === SUB_IN && x[2] === k)) {
      const to = ids.get(l[3])!;
      if (src) out.push([++link, src[1], src[2], to, l[4], l[5]]);
      else if (wi >= 0 && Array.isArray(inst.widgets_values) && wi < inst.widgets_values.length) {
        const node = made.find(n => n.id === to)!, name = node.inputs?.[l[4]]?.widget?.name ?? node.inputs?.[l[4]]?.name;
        const at = name ? widgetAt(node, name) : -1;
        if (at >= 0 && Array.isArray(node.widgets_values)) node.widgets_values[at] = inst.widgets_values[wi];
      }
    }
  });
  (def.outputs ?? []).forEach((_, k) => {
    const src = dl.find(l => l[3] === SUB_OUT && l[4] === k);
    if (!src || src[1] === SUB_IN) return;
    for (const l of gl.filter(x => x[1] === instId && x[2] === k)) out.push([l[0], ids.get(src[1])!, src[2], l[3], l[4], l[5]]);
  });
  let next: Workflow = relink({ ...g, nodes: [...g.nodes.filter(n => n.id !== instId), ...made], links: withLinks(g, out) });
  next = { ...next, last_node_id: Math.max(next.last_node_id ?? 0, top.node + made.length), last_link_id: Math.max(next.last_link_id ?? 0, link) };
  let root = withGraph(wf, path, next);
  let used = false;
  eachGraph(root, x => { if (x.nodes.some(n => n.type === def.id)) used = true; return x; });
  if (!used) root = eachGraph(root, x => x.definitions?.subgraphs ? { ...x, definitions: { ...x.definitions, subgraphs: x.definitions.subgraphs.filter(d => d.id !== def.id) } } : x);
  return [root, made.map(n => n.id)];
}

/** A subgraph placed as a new node (from the node search). */
export function place(g: Workflow, def: Workflow, pos: [number, number], id: number): [Workflow, number] {
  return [{ ...g, nodes: [...g.nodes, instance(g, def, pos, id)], last_node_id: Math.max(g.last_node_id ?? 0, id) }, id];
}

/** The spec of an instance's input: that of the widget it sets inside (for its field), if it sets one. */
export function ioSpec(def: Workflow, k: number, defs: Record<string, NodeDef> | undefined, layouts: Record<string, CanvasWidget[]> | undefined) {
  const t = innerTarget(def, k);
  const d = t && defs?.[t.node.type];
  const spec = d ? inputSpecs(d).find(([name]) => name === t.input)?.[1] : undefined;
  const layout = t ? layouts?.[t.node.type] ?? [] : [];
  const at = t ? layout.findIndex(w => w.input === t.input) : -1;
  const value = t && at >= 0 && Array.isArray(t.node.widgets_values) ? t.node.widgets_values[at] : undefined;
  return spec && isWidget(spec) ? { spec, value, type: specType(spec) } : null;
}

