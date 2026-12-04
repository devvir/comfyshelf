// A ComfyUI workflow file, as the canvas edits it: the file itself is the document (nothing it holds is lost
// on saving), and these are the edits: move, connect, disconnect, set a widget, add, remove, mute, bypass.
// Node definitions and widget order come from the engine (/api/canvas/nodes; app/canvas.py makes the order).
import type { components } from '../../api/schema';

export type CanvasWidget = components['schemas']['CanvasWidget'];

export interface Slot { name: string; type: string; link?: number | null; links?: number[] | null; widget?: { name: string }; slot_index?: number; [k: string]: unknown }
export interface WfNode {
  id: number; type: string; pos: [number, number] | { 0: number; 1: number }; size?: [number, number] | Record<string, number>;
  mode?: number; order?: number; title?: string; inputs?: Slot[]; outputs?: Slot[]; widgets_values?: unknown[] | Record<string, unknown>;
  properties?: Record<string, unknown>; color?: string; bgcolor?: string; flags?: Record<string, unknown>; [k: string]: unknown;
}
export type WfLink = [number, number, number, number, number, string];
export interface Group { title: string; bounding: [number, number, number, number]; color?: string; [k: string]: unknown }
export interface Workflow {
  last_node_id?: number; last_link_id?: number; nodes: WfNode[]; links: (WfLink | Record<string, unknown>)[];
  groups?: Group[]; extra?: Record<string, unknown>; version?: number; [k: string]: unknown;
}

export interface Spec { 0: unknown; 1?: Record<string, unknown> }
export interface NodeDef {
  name: string; display_name?: string; category?: string; description?: string; output_node?: boolean;
  input?: { required?: Record<string, Spec>; optional?: Record<string, Spec>; hidden?: Record<string, Spec> };
  input_order?: { required?: string[]; optional?: string[] };
  output?: string[]; output_name?: string[];
}

export const MUTED = 2, BYPASSED = 4;
export const VIRTUAL = new Set(['Reroute', 'PrimitiveNode', 'Note', 'MarkdownNote', 'SetNode', 'GetNode']);
const WIDGET_TYPES = new Set(['INT', 'FLOAT', 'STRING', 'BOOLEAN', 'COMBO']);

/** A definition's inputs in its order (required, then optional), without the hidden ones. */
export function inputSpecs(d: NodeDef): [string, Spec][] {
  const out: [string, Spec][] = [];
  for (const part of ['required', 'optional'] as const) {
    const specs = d.input?.[part] ?? {};
    for (const name of d.input_order?.[part] ?? Object.keys(specs)) if (specs[name]) out.push([name, specs[name]]);
  }
  return out;
}

export const specType = (s: Spec) => Array.isArray(s[0]) ? 'COMBO' : String(s[0]);
export const specOpts = (s: Spec) => (s[1] ?? {}) as Record<string, any>;
export const comboOptions = (s: Spec): unknown[] => Array.isArray(s[0]) ? s[0] : (specOpts(s).options ?? []);
export const isWidget = (s: Spec) => WIDGET_TYPES.has(specType(s)) && !specOpts(s).forceInput;

export function linkOf(l: WfLink | Record<string, any>): WfLink {
  return Array.isArray(l) ? l as WfLink : [l.id, l.origin_id, l.origin_slot, l.target_id, l.target_slot, l.type];
}
export const xy = (p: WfNode['pos']): [number, number] => Array.isArray(p) ? [p[0], p[1]] : [p[0], p[1]];
export const wh = (s: WfNode['size']): [number, number] => !s ? [300, 100] : Array.isArray(s) ? [s[0], s[1]] : [s[0] ?? 300, s[1] ?? 100];

/** Types that may be connected: the same, a wildcard, or lists sharing one (litegraph's rule). */
export function fits(a: unknown, b: unknown): boolean {
  const t = (x: unknown) => x == null || x === '' || x === 0 ? ['*'] : String(x).toUpperCase().split(',').map(s => s.trim());
  const ta = t(a), tb = t(b);
  return ta.includes('*') || tb.includes('*') || ta.some(x => tb.includes(x));
}

/** The default value of a widget's input. */
export function defaultOf(s: Spec): unknown {
  const o = specOpts(s), t = specType(s);
  if ('default' in o) return o.default;
  if (t === 'COMBO') return comboOptions(s)[0] ?? '';
  return ({ INT: 0, FLOAT: 0, STRING: '', BOOLEAN: false } as Record<string, unknown>)[t];
}

// ---------------------------------------------------------------- edits (each returns a new document)
const clone = (wf: Workflow): Workflow => structuredClone(wf);
const nodeIn = (wf: Workflow, id: number) => wf.nodes.find(n => n.id === id)!;
const links = (wf: Workflow) => wf.links.map(linkOf);

export function move(wf: Workflow, id: number, pos: [number, number]): Workflow {
  return { ...wf, nodes: wf.nodes.map(n => n.id === id ? { ...n, pos } : n) };
}

export function setWidget(wf: Workflow, id: number, index: number, value: unknown): Workflow {
  return {
    ...wf, nodes: wf.nodes.map(n => {
      if (n.id !== id || !Array.isArray(n.widgets_values)) return n;
      const v = [...n.widgets_values];
      v[index] = value;
      return { ...n, widgets_values: v };
    }),
  };
}

export function setNode(wf: Workflow, id: number, patch: Partial<WfNode>): Workflow {
  return { ...wf, nodes: wf.nodes.map(n => n.id === id ? { ...n, ...patch } : n) };
}

export function disconnect(wf0: Workflow, linkId: number): Workflow {
  const wf = clone(wf0);
  const l = links(wf).find(x => x[0] === linkId);
  wf.links = links(wf).filter(x => x[0] !== linkId);
  if (!l) return wf;
  const src = wf.nodes.find(n => n.id === l[1]), dst = wf.nodes.find(n => n.id === l[3]);
  const out = src?.outputs?.[l[2]];
  if (out) out.links = (out.links ?? []).filter(x => x !== linkId);
  const inp = dst?.inputs?.[l[4]];
  if (inp && inp.link === linkId) inp.link = null;
  return wf;
}

/** An output wired into an input (by name: a socket, or a widget's input); what was wired there is undone. */
export function connect(wf0: Workflow, from: number, slot: number, to: number, input: string, def: NodeDef | undefined): Workflow {
  let wf = clone(wf0);
  const dst = nodeIn(wf, to), src = nodeIn(wf, from);
  dst.inputs ??= [];
  let i = dst.inputs.findIndex(x => x.name === input);
  if (i >= 0 && dst.inputs[i].link != null) {
    wf = disconnect(wf, dst.inputs[i].link!);
    return connect(wf, from, slot, to, input, def);
  }
  if (i < 0) {  // a widget turned into an input
    const spec = def ? inputSpecs(def).find(([n]) => n === input)?.[1] : undefined;
    dst.inputs.push({ name: input, type: spec ? specType(spec) : '*', widget: { name: input }, link: null });
    i = dst.inputs.length - 1;
  }
  const id = (wf.last_link_id ?? Math.max(0, ...links(wf).map(l => l[0]))) + 1;
  wf.last_link_id = id;
  const type = String(src.outputs?.[slot]?.type ?? '*');
  wf.links = [...links(wf), [id, from, slot, to, i, type]];
  dst.inputs[i].link = id;
  const out = src.outputs?.[slot];
  if (out) out.links = [...(out.links ?? []), id];
  return wf;
}

export function remove(wf0: Workflow, ids: number[]): Workflow {
  let wf = wf0;
  for (const l of links(wf0)) if (ids.includes(l[1]) || ids.includes(l[3])) wf = disconnect(wf, l[0]);
  return { ...wf, nodes: wf.nodes.filter(n => !ids.includes(n.id)) };
}

/** A new node of a type, at a place, with its widgets at their defaults. */
export function add(wf: Workflow, type: string, def: NodeDef, widgets: CanvasWidget[], pos: [number, number]): [Workflow, number] {
  const id = Math.max(wf.last_node_id ?? 0, ...wf.nodes.map(n => n.id)) + 1;
  const specs = new Map(inputSpecs(def));
  const values = widgets.map(w => w.prompt && w.input ? defaultOf(specs.get(w.input)!)
    : w.name === 'control_after_generate' ? (w.default ?? 'randomize') : w.name === 'upload' ? 'image' : '');
  const node: WfNode = {
    id, type, pos, size: [320, 60 + 26 * (specs.size + (def.output?.length ?? 0))], flags: {}, order: wf.nodes.length, mode: 0,
    inputs: inputSpecs(def).filter(([, s]) => !isWidget(s)).map(([name, s]) => ({ name, type: specType(s), link: null })),
    outputs: (def.output ?? []).map((t, i) => ({ name: def.output_name?.[i] ?? t, type: t, links: [], slot_index: i })),
    properties: { 'Node name for S&R': type }, widgets_values: values,
  };
  return [{ ...wf, last_node_id: id, nodes: [...wf.nodes, node] }, id];
}

export const empty = (): Workflow => ({ last_node_id: 0, last_link_id: 0, nodes: [], links: [], groups: [], config: {}, extra: {}, version: 0.4 });

// ---------------------------------------------------------------- "control after generate", as the page does once a job is queued
const CONTROL = ['fixed', 'increment', 'decrement', 'randomize'];
const RANDOM_MAX = 2 ** 50;  // the page's ceiling for random seeds

function controlled(value: unknown, how: unknown, spec: Spec | null): unknown {
  if (how === 'fixed' || !CONTROL.includes(String(how))) return value;
  if (spec && specType(spec) === 'COMBO') {
    const opts = comboOptions(spec), i = opts.indexOf(value);
    if (!opts.length) return value;
    return opts[how === 'randomize' ? Math.floor(Math.random() * opts.length)
      : how === 'increment' ? Math.min(opts.length - 1, i + 1) : Math.max(0, i - 1)];
  }
  const o = spec ? specOpts(spec) : {}, min = o.min ?? 0, max = Math.min(o.max ?? RANDOM_MAX, RANDOM_MAX), step = o.step ?? 1;
  const v = Number(value) || 0;
  if (how === 'randomize') return Math.floor(min + Math.random() * (max - min));
  return Math.min(max, Math.max(min, how === 'increment' ? v + step : v - step));
}

/** The workflow after a run: values with "control after generate" moved on (new seed...), unless wired in. */
export function afterRun(wf: Workflow, defs: Record<string, NodeDef>, layouts: Record<string, CanvasWidget[]>): Workflow {
  return {
    ...wf, nodes: wf.nodes.map(n => {
      const v = n.widgets_values;
      if (!Array.isArray(v) || n.mode === MUTED || n.mode === BYPASSED) return n;
      const out = [...v];
      if (n.type === 'PrimitiveNode') {
        if (v.length > 1 && typeof v[0] === 'number') out[0] = controlled(v[0], v[1], null);
      } else {
        const layout = layouts[n.type] ?? [], specs = new Map(defs[n.type] ? inputSpecs(defs[n.type]) : []);
        layout.forEach((w, i) => {
          if (w.name !== 'control_after_generate' || !w.control_of) return;
          const at = layout.findIndex(x => x.name === w.control_of);
          if (at < 0 || n.inputs?.some(x => x.name === w.control_of && x.link != null)) return;
          out[at] = controlled(v[at], v[i], specs.get(w.control_of) ?? null);
        });
      }
      return out.every((x, i) => x === v[i]) ? n : { ...n, widgets_values: out };
    }),
  };
}

// ---------------------------------------------------------------- copy and paste
export interface Clip { nodes: WfNode[]; links: WfLink[] }

/** Nodes and the links that run into them (pasting keeps the ones between them; with keepInputs, also those from outside). */
export function copyOf(wf: Workflow, ids: number[]): Clip {
  return { nodes: structuredClone(wf.nodes.filter(n => ids.includes(n.id))), links: wf.links.map(linkOf).filter(l => ids.includes(l[3])) };
}

/** A clip added with new ids, its top-left at `at`. Returns the new ids. */
export function paste(wf0: Workflow, clip: Clip, at: [number, number], keepInputs = false): [Workflow, number[]] {
  if (!clip.nodes.length) return [wf0, []];
  const wf = structuredClone(wf0);
  let nid = Math.max(wf.last_node_id ?? 0, 0, ...wf.nodes.map(n => n.id)), lid = Math.max(wf.last_link_id ?? 0, 0, ...wf.links.map(l => linkOf(l)[0]));
  const ids = new Map<number, number>(), x0 = Math.min(...clip.nodes.map(n => xy(n.pos)[0])), y0 = Math.min(...clip.nodes.map(n => xy(n.pos)[1]));
  const made = clip.nodes.map(n0 => {
    const n = structuredClone(n0), [x, y] = xy(n.pos);
    ids.set(n0.id, n.id = ++nid);
    n.pos = [at[0] + x - x0, at[1] + y - y0];
    n.inputs?.forEach(i => { i.link = null; });
    n.outputs?.forEach(o => { o.links = []; });
    return n;
  });
  wf.nodes.push(...made);
  wf.links = wf.links.map(linkOf);
  for (const l of clip.links) {
    const from = ids.get(l[1]) ?? (keepInputs && wf.nodes.some(n => n.id === l[1]) ? l[1] : null), to = ids.get(l[3])!;
    if (from == null) continue;
    const src = wf.nodes.find(n => n.id === from)!, dst = wf.nodes.find(n => n.id === to)!, id = ++lid;
    if (!src.outputs?.[l[2]] || !dst.inputs?.[l[4]]) continue;
    wf.links.push([id, from, l[2], to, l[4], l[5]]);
    dst.inputs[l[4]].link = id;
    src.outputs[l[2]].links = [...(src.outputs[l[2]].links ?? []), id];
  }
  wf.last_node_id = nid;
  wf.last_link_id = lid;
  return [wf, made.map(n => n.id)];
}
