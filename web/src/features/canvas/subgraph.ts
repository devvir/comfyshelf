// Subgraphs, as ComfyUI keeps them: definitions in the workflow (definitions.subgraphs), each a graph of its
// own with inputs and outputs (links from SUB_IN, to SUB_OUT), placed as instance nodes whose type is the
// definition's id. Here: finding the graph being edited (a path of instance ids), putting it back, adding and
// removing a subgraph's inputs and outputs (every instance follows), turning nodes into a subgraph and back.
import { BYPASSED, controlled, inputSpecs, isWidget, layoutOf, linkOf, MUTED, specType, SUB_IN, SUB_OUT, withLinks, xy, type CanvasWidget, type NodeDef, type SubIO, type WfLink, type WfNode, type Workflow } from './doc';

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
export function eachGraph(wf: Workflow, fn: (g: Workflow) => Workflow): Workflow {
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

/** A subgraph's input k sets a widget inside (it shows as a widget on its instances). */
export function setsWidget(def: Workflow, k: number): boolean {
  return def.links.map(linkOf).some(l => l[1] === SUB_IN && l[2] === k && !!def.nodes.find(n => n.id === l[3])?.inputs?.[l[4]]?.widget);
}

/** An instance's widget values, as the page keeps them: in the order of properties.proxyWidgets ([node id,
 * widget]; "-1": the instance's own input), else in the order of the subgraph's inputs that set a widget.
 * Each: the value's place, its label, the subgraph input (by name) or the inner node it sets. */
export interface Promoted { index: number; name: string; input: string | null; node: number | null }
export function promoted(n: WfNode, def: Workflow): Promoted[] {
  const proxies = n.properties?.proxyWidgets;
  if (Array.isArray(proxies) && proxies.length)
    return (proxies as [string | number, string][]).map(([id, name], index) => String(id) === '-1'
      ? { index, name, input: name, node: null } : { index, name, input: null, node: Number(id) });
  const out: Promoted[] = [];
  (def.inputs ?? []).forEach((io, k) => { if (setsWidget(def, k)) out.push({ index: out.length, name: io.name, input: io.name, node: null }); });
  return out;
}

/** An instance's socket for a subgraph input (instances list an input only once it's linked or added here). */
const hostSlot = (n: WfNode, name: string) => (n.inputs ?? []).findIndex(i => i.name === name);

/** The inner input a subgraph input feeds first: (node, input name), for its spec and current value. */
export function innerTarget(def: Workflow, k: number): { node: WfNode; input: string } | null {
  const l = def.links.map(linkOf).find(x => x[1] === SUB_IN && x[2] === k);
  const node = l && def.nodes.find(n => n.id === l[3]);
  const input = node?.inputs?.[l![4]]?.name;
  return node && input ? { node, input } : null;
}

/** The inner node and input an instance's promoted value sets. */
export function promotedTarget(def: Workflow, p: Promoted): { node: WfNode; input: string } | null {
  const k = p.input != null ? (def.inputs ?? []).findIndex(io => io.name === p.input) : -1;
  const node = k < 0 && p.node != null ? def.nodes.find(x => x.id === p.node) : undefined;
  return k >= 0 ? innerTarget(def, k) : node ? { node, input: p.name } : null;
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
        ...(widget && Array.isArray(n.properties?.proxyWidgets) && n.properties.proxyWidgets.length
          && { properties: { ...n.properties, proxyWidgets: [...n.properties.proxyWidgets as unknown[], ['-1', unique]] } }),
      }),
  }));
  return [out, k];
}

/** A subgraph's input or output taken away, with its links inside and on every instance. */
export function removeIO(wf: Workflow, defId: string, kind: 'inputs' | 'outputs', k: number): Workflow {
  const def = definitions(wf).get(defId)!, io = kind === 'inputs' ? SUB_IN : SUB_OUT, name = def[kind]?.[k]?.name ?? '';
  const inner = def.links.map(linkOf).flatMap((l): WfLink[] => {
    const at = io === SUB_IN ? l[1] === SUB_IN && l[2] : l[3] === SUB_OUT && l[4];
    if (at === k) return [];
    if (typeof at === 'number' && at > k) return [io === SUB_IN ? [l[0], l[1], l[2] - 1, l[3], l[4], l[5]] : [l[0], l[1], l[2], l[3], l[4] - 1, l[5]]];
    return [l];
  });
  let out = putDef(wf, relink({ ...def, [kind]: (def[kind] ?? []).filter((_, i) => i !== k), links: withLinks(def, inner) }));
  out = eachGraph(out, g => {
    const insts = g.nodes.filter(n => n.type === defId);
    if (!insts.length) return g;
    const slot = new Map(insts.map(n => [n.id, kind === 'inputs' ? hostSlot(n, name) : k]));  // the instance's own place for it
    const ls = g.links.map(linkOf).flatMap((l): WfLink[] => {
      const at = kind === 'inputs' ? slot.get(l[3]) : slot.get(l[1]);
      if (at == null || at < 0) return [l];
      if (kind === 'inputs') return l[4] === at ? [] : [l[4] > at ? [l[0], l[1], l[2], l[3], l[4] - 1, l[5]] : l];
      return l[2] === at ? [] : [l[2] > at ? [l[0], l[1], l[2] - 1, l[3], l[4], l[5]] : l];
    });
    const nodes = g.nodes.map(n => {
      if (!slot.has(n.id)) return n;
      if (kind === 'outputs') return { ...n, outputs: n.outputs?.filter((_, i) => i !== k) };
      const p = promoted(n, def).find(x => x.input === name), at = slot.get(n.id)!;
      const values = p && Array.isArray(n.widgets_values) ? n.widgets_values.filter((_, i) => i !== p.index) : n.widgets_values;
      const proxies = Array.isArray(n.properties?.proxyWidgets) ? (n.properties!.proxyWidgets as unknown[]).filter((_, i) => i !== p?.index) : undefined;
      return { ...n, inputs: at >= 0 ? n.inputs?.filter((_, i) => i !== at) : n.inputs, widgets_values: values,
        ...(proxies && { properties: { ...n.properties, proxyWidgets: proxies } }) };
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
  const values = Array.isArray(inst.widgets_values) ? inst.widgets_values : [], kept = promoted(inst, def);
  const put = (node: WfNode | undefined, name: string | undefined, v: unknown) => {
    const at = node && name ? widgetAt(node, name) : -1;
    if (node && at >= 0 && Array.isArray(node.widgets_values) && v !== undefined) node.widgets_values[at] = v;
  };
  (def.inputs ?? []).forEach((io, k) => {
    const slot = hostSlot(inst, io.name), src = gl.find(l => l[3] === instId && l[4] === slot), p = kept.find(x => x.input === io.name);
    for (const l of dl.filter(x => x[1] === SUB_IN && x[2] === k)) {
      const to = ids.get(l[3])!;
      if (src) out.push([++link, src[1], src[2], to, l[4], l[5]]);
      else if (p) { const node = made.find(n => n.id === to); put(node, node?.inputs?.[l[4]]?.widget?.name ?? node?.inputs?.[l[4]]?.name, values[p.index]); }
    }
  });
  for (const p of kept) if (p.node != null) put(made.find(n => n.id === ids.get(p.node!)), p.name, values[p.index]);  // a widget inside, set on the instance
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


/** Every widget value equal to `from` set to `to`, in the workflow and its subgraphs (a model swapped for another). */
export function swapValue(wf: Workflow, from: string, to: string): Workflow {
  return eachGraph(wf, g => ({ ...g, nodes: g.nodes.map(n => Array.isArray(n.widgets_values) && n.widgets_values.includes(from)
    ? { ...n, widgets_values: n.widgets_values.map(v => v === from ? to : v) } : n) }));
}


/** After a run, an instance's own value for a widget inside (a seed set from outside) follows that widget's control
 *  after generate (randomize, increment...), as the node's own value would: afterRun leaves a wired widget alone.
 *  Instances inside subgraphs too. */
export function instancesAfterRun(wf: Workflow, defs: Record<string, NodeDef>, layouts: Record<string, CanvasWidget[]>): Workflow {
  const subs = definitions(wf);
  const step = (g: Workflow): Workflow => {
    let changed = false;
    const nodes = g.nodes.map(n => {
      const def = subs.get(n.type), v = n.widgets_values;
      if (!def || !Array.isArray(v) || n.mode === MUTED || n.mode === BYPASSED) return n;
      const out = [...v];
      for (const p of promoted(n, def)) {
        const t = promotedTarget(def, p);
        const d = t && defs[t.node.type];
        if (!t || !d || !Array.isArray(t.node.widgets_values)) continue;
        const layout = layoutOf(d, t.node.widgets_values, layouts[t.node.type] ?? [], t.node.inputs);
        const at = layout.findIndex(w => w.name === t.input), ctl = layout.findIndex(w => w.name === 'control_after_generate' && w.control_of === t.input);
        if (at < 0 || ctl < 0 || p.index >= out.length) continue;
        out[p.index] = controlled(out[p.index], t.node.widgets_values[ctl], layout[at].spec ?? null);
      }
      if (out.every((x, i) => x === v[i])) return n;
      changed = true;
      return { ...n, widgets_values: out };
    });
    const inner = g.definitions?.subgraphs?.map(step);
    const innerChanged = !!inner && inner.some((d, i) => d !== g.definitions!.subgraphs![i]);
    return changed || innerChanged ? { ...g, nodes, ...(inner && { definitions: { ...g.definitions, subgraphs: inner } }) } : g;
  };
  return step(wf);
}
