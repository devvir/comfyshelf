// A ComfyUI workflow file, as the canvas edits it: the file itself is the document (nothing it holds is lost
// on saving), and these are the edits: move, connect, disconnect, set a widget, add, remove, mute, bypass.
// Node definitions and widget order come from the engine (/api/canvas/nodes; app/canvas.py makes the order).
import type { components } from '../../api/schema';
import { SEED_MAX } from '../task/seeds';

export type CanvasWidget = components['schemas']['CanvasWidget'];

export interface Slot { name: string; type: string; link?: number | null; links?: number[] | null; widget?: { name: string }; slot_index?: number; [k: string]: unknown }
export interface WfNode {
  id: number; type: string; pos: [number, number] | { 0: number; 1: number }; size?: [number, number] | Record<string, number>;
  mode?: number; order?: number; title?: string; inputs?: Slot[]; outputs?: Slot[]; widgets_values?: unknown[] | Record<string, unknown>;
  properties?: Record<string, unknown>; color?: string; bgcolor?: string; flags?: Record<string, unknown>; [k: string]: unknown;
}
export type WfLink = [number, number, number, number, number, string];
export interface Group { title: string; bounding: [number, number, number, number]; color?: string; [k: string]: unknown }
/** A subgraph's input or output (on its own canvas: the IO nodes' slots; on an instance: its sockets). */
export interface SubIO { id: string; name: string; type: string; linkIds?: number[]; label?: string; [k: string]: unknown }
export interface IONode { id: number; bounding: [number, number, number, number]; [k: string]: unknown }
export interface Workflow {
  last_node_id?: number; last_link_id?: number; nodes: WfNode[]; links: (WfLink | Record<string, unknown>)[];
  groups?: Group[]; extra?: Record<string, unknown>; version?: number;
  definitions?: { subgraphs?: Workflow[]; [k: string]: unknown };
  // a subgraph's own
  id?: string; name?: string; inputs?: SubIO[]; outputs?: SubIO[]; inputNode?: IONode; outputNode?: IONode; state?: Record<string, unknown>;
  [k: string]: unknown;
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
// the types ComfyUI's own page makes a field for (as app/canvas.py)
const WIDGET_TYPES = new Set(['INT', 'FLOAT', 'STRING', 'BOOLEAN', 'MARKDOWN', 'COMBO', 'IMAGEUPLOAD', 'COLOR', 'IMAGECOMPARE', 'BOUNDING_BOX', 'CHART', 'GALLERIA',
  'PAINTER', 'COMPOSITOR', 'TEXTAREA', 'CURVE', 'RANGE', 'VIDEO_EDIT', 'RESOLUTION_PREVIEW', 'BOUNDING_BOXES', 'LIGHT_INFO_PREVIEW', 'COLORS']);
// types that are always wired: never a pack's own field
const SOCKETS = new Set(['*', 'MODEL', 'CLIP', 'VAE', 'CONDITIONING', 'LATENT', 'IMAGE', 'MASK', 'AUDIO', 'VIDEO', 'SAMPLER', 'SIGMAS', 'NOISE',
  'GUIDER', 'CONTROL_NET', 'CLIP_VISION', 'CLIP_VISION_OUTPUT', 'STYLE_MODEL', 'UPSCALE_MODEL']);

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
export const DYNAMIC_COMBO = 'COMFY_DYNAMICCOMBO_V3', AUTOGROW = 'COMFY_AUTOGROW_V3', MATCHTYPE = 'COMFY_MATCHTYPE_V3';
/** An input the page makes a widget for (as app/canvas.py's _is_widget). */
export const isWidget = (s: Spec) => {
  const o = specOpts(s);
  return !o.forceInput && (WIDGET_TYPES.has(specType(s)) || specType(s) === DYNAMIC_COMBO || !!o.socketless || !!o.widgetType);
};
const UPLOADS = ['image_upload', 'video_upload', 'animated_image_upload', 'audio_upload', 'file_upload'];

/** A widget as laid out on a node: its place in widgets_values, the input it sets (if any), its spec. */
export interface Laid { name: string; input: string | null; prompt: boolean; control_of?: string | null; default?: string | null; spec?: Spec; page?: string | null; own?: boolean }

const hasDynamic = new WeakMap<NodeDef, boolean>();
const dynamic = (d: NodeDef) => {
  let v = hasDynamic.get(d);
  if (v === undefined) hasDynamic.set(d, v = inputSpecs(d).some(([, sp]) => specType(sp) === DYNAMIC_COMBO));
  return v;
};
const choiceOf = (spec: Spec, value: unknown) => {
  const opts = (specOpts(spec).options ?? []) as { key: string; inputs?: { required?: Record<string, Spec>; optional?: Record<string, Spec> } }[];
  const key = value ?? specOpts(spec).default ?? opts[0]?.key;
  return opts.find(o => String(o.key) === String(key));
};

function lay(out: Laid[], name: string, spec: Spec, values: unknown[] | null, prefix: string) {
  const t = specType(spec), o = specOpts(spec), full = prefix + name;
  out.push({ name: full, input: full, prompt: true, spec });
  let control = o.control_after_generate;
  if (t === 'INT' && control == null) control = full === 'seed' || full === 'noise_seed';
  if (control && ['INT', 'FLOAT', 'COMBO'].includes(t)) {
    out.push({ name: 'control_after_generate', input: null, prompt: false, control_of: full, default: typeof control === 'string' ? control : 'randomize' });
    if (t === 'COMBO') out.push({ name: 'control_filter_list', input: null, prompt: false });
  }
  if (t === 'COMBO' && UPLOADS.some(u => o[u])) out.push({ name: 'upload', input: null, prompt: false });
  if (t === DYNAMIC_COMBO) {
    const at = out.length - 1, choice = choiceOf(spec, values && at < values.length ? values[at] : undefined);
    for (const part of ['required', 'optional'] as const)
      for (const [k, sub] of Object.entries(choice?.inputs?.[part] ?? {})) if (isWidget(sub)) lay(out, k, sub, values, full + '.');
  }
}

/** A node's fields as its file has them (app/canvas.py's laid): its widgets, and those its pack's own page code makes
 * (a type only the pack knows). The file tells these: it has a value more for each, and no socket for it. */
export function layoutOf(d: NodeDef, values: unknown[] | null, base: CanvasWidget[], sockets: Slot[] | undefined): Laid[] {
  const plain = base.filter(w => !w.own), laid = known(d, values, plain);
  if (!values || values.length <= laid.length || plain.some(w => w.page)) return laid;
  const wired = new Set((sockets ?? []).filter(x => !x.widget).map(x => x.name));
  const own = inputSpecs(d).filter(([name, spec]) => mayBeOwn(spec) && !wired.has(name)).map(([name]) => name);
  return own.length && laid.length + own.length <= values.length ? withOwn(laid, d, own) : laid;
}

const mayBeOwn = (s: Spec) => !isWidget(s) && !specOpts(s).forceInput && !SOCKETS.has(specType(s)) && !specType(s).startsWith('COMFY_');

/** A layout with these inputs as fields too, each at its place among the node's inputs. */
function withOwn(laid: Laid[], d: NodeDef, names: string[]): Laid[] {
  const specs = inputSpecs(d), at = new Map(specs.map(([name], i) => [name, i])), out = [...laid];
  for (const name of names) {
    const before = out.findIndex(w => w.input && (at.get(w.input.split('.')[0]) ?? -1) > at.get(name)!);
    out.splice(before < 0 ? out.length : before, 0, { name, input: name, prompt: true, spec: specs[at.get(name)!][1], own: true });
  }
  return out;
}

/** Whether a node's values can be told apart: a pack's page code can make fields that no definition names, and a value
 * set by its place would then be another field's. */
export const tellsApart = (laid: Laid[], values: unknown[]) => {
  let n = values.length;
  while (n > laid.length && values[n - 1] == null) n--;  // a display the page adds after the fields
  return n <= laid.length;
};

/** A node's widgets for its values (a dynamic combo's choice adds its own); base: the engine's layout for the type. */
function known(d: NodeDef, values: unknown[] | null, base: CanvasWidget[]): Laid[] {
  if (!dynamic(d) || base.some(w => w.page)) {
    const specs = new Map(inputSpecs(d));
    return base.map(w => ({ ...w, spec: w.input ? specs.get(w.input) : undefined }));
  }
  const out: Laid[] = [];
  for (const [name, spec] of inputSpecs(d)) if (isWidget(spec)) lay(out, name, spec, values, '');
  return out;
}

/** The sockets a node of a type has (for its values): inputs that aren't widgets, a growing group's first
 * entries, a dynamic combo's current choice's own. */
export function socketsOf(d: NodeDef, values: unknown[] | null, base: CanvasWidget[]): { name: string; type: string }[] {
  const out: { name: string; type: string }[] = [], laid = dynamic(d) ? known(d, values, base) : [];
  const add = (name: string, spec: Spec, prefix: string) => {
    const t = specType(spec), o = specOpts(spec), full = prefix + name;
    if (t === AUTOGROW) {
      const tpl = (o.template ?? {}) as { input?: { required?: Record<string, Spec>; optional?: Record<string, Spec> }; min?: number; names?: string[]; prefix?: string };
      const specs = [...Object.entries(tpl.input?.required ?? {}), ...Object.entries(tpl.input?.optional ?? {})];
      for (let i = 0; i < Math.max(tpl.min ?? 1, 1); i++)
        for (const [k, sp] of specs) out.push({ name: `${full}.${tpl.names ? tpl.names[i] : (specs.length === 1 ? tpl.prefix ?? '' : k) + i}`, type: specType(sp) });
    } else if (t === MATCHTYPE) out.push({ name: full, type: String((o.template as { allowed_types?: string } | undefined)?.allowed_types ?? '*') });
    else if (t === DYNAMIC_COMBO) {
      const at = laid.findIndex(w => w.name === full), choice = choiceOf(spec, at >= 0 && values ? values[at] : undefined);
      for (const part of ['required', 'optional'] as const)
        for (const [k, sub] of Object.entries(choice?.inputs?.[part] ?? {})) if (!isWidget(sub)) add(k, sub, full + '.');
    } else if (!isWidget(spec)) out.push({ name: full, type: t });
  };
  for (const [name, spec] of inputSpecs(d)) add(name, spec, '');
  return out;
}

/** A widget's value set; when the node's layout changes with it (a dynamic combo's choice), the other values
 * follow by name and the sockets of the choice come and go (their links with them). */
export function setValue(wf0: Workflow, id: number, index: number, value: unknown, d: NodeDef | undefined, base: CanvasWidget[]): Workflow {
  const n0 = wf0.nodes.find(n => n.id === id);
  if (!n0) return wf0;
  const old = Array.isArray(n0.widgets_values) ? n0.widgets_values : [];
  const next = [...old];
  next[index] = value;
  if (!d || !dynamic(d)) return setWidget(wf0, id, index, value);
  const before = layoutOf(d, old, base, n0.inputs);
  const after = withOwn(known(d, next, base.filter(w => !w.own)), d, before.filter(w => w.own).map(w => w.name));
  if (before.map(w => w.name).join() === after.map(w => w.name).join()) return setWidget(wf0, id, index, value);
  const byName = new Map(before.map((w, i) => [w.name + (w.control_of ?? ''), next[i]]));
  const values = after.map(w => byName.has(w.name + (w.control_of ?? '')) ? byName.get(w.name + (w.control_of ?? ''))
    : w.spec ? defaultOf(w.spec) : w.name === 'control_after_generate' ? w.default ?? 'randomize' : '');
  let wf = setNode(wf0, id, { widgets_values: values });
  const want = socketsOf(d, values, base), had = socketsOf(d, old, base);
  const gone = had.filter(x => !want.some(y => y.name === x.name)).map(x => x.name), fresh = want.filter(x => !had.some(y => y.name === x.name));
  for (const name of gone) {
    const slot = wf.nodes.find(n => n.id === id)!.inputs?.find(x => x.name === name);
    if (slot?.link != null) wf = disconnect(wf, slot.link);
  }
  // removing sockets moves those after them: links follow
  const n = wf.nodes.find(x => x.id === id)!, keep = (n.inputs ?? []).filter(x => !gone.includes(x.name));
  const inputs = [...keep, ...fresh.map(x => ({ name: x.name, type: x.type, link: null }))];
  const slotOf = new Map(inputs.map((x, i) => [x.name, i]));
  wf = { ...wf, links: withLinks(wf, links(wf).map(l => l[3] === id ? [l[0], l[1], l[2], l[3], slotOf.get(n.inputs![l[4]].name) ?? l[4], l[5]] as WfLink : l)) };
  return setNode(wf, id, { inputs });
}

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
// A graph is the workflow itself or a subgraph inside it (ComfyUI keeps a subgraph's links as objects: kept so).
// In a subgraph, links from its inputs start at node SUB_IN, links to its outputs end at SUB_OUT.
export const SUB_IN = -10, SUB_OUT = -20;
const clone = (wf: Workflow): Workflow => structuredClone(wf);
const nodeIn = (wf: Workflow, id: number) => wf.nodes.find(n => n.id === id)!;
const links = (wf: Workflow) => wf.links.map(linkOf);
const asObjects = (wf: Workflow) => !!wf.inputNode || wf.links.some(l => !Array.isArray(l));
const toObject = (l: WfLink) => ({ id: l[0], origin_id: l[1], origin_slot: l[2], target_id: l[3], target_slot: l[4], type: l[5] });
/** Links written back in the form the graph keeps them. */
export const withLinks = (wf: Workflow, ls: WfLink[]): Workflow['links'] => asObjects(wf) ? ls.map(toObject) : ls;

/** New ids start above these (set from the whole workflow: a subgraph's ids stay apart from the rest). */
export const floor = { node: 0, link: 0 };
const nextLink = (wf: Workflow) => Math.max(floor.link, wf.last_link_id ?? 0, (wf.state as { lastLinkId?: number } | undefined)?.lastLinkId ?? 0, 0, ...links(wf).map(l => l[0])) + 1;
const nextNode = (wf: Workflow) => Math.max(floor.node, wf.last_node_id ?? 0, (wf.state as { lastNodeId?: number } | undefined)?.lastNodeId ?? 0, 0, ...wf.nodes.map(n => n.id)) + 1;
function bump(wf: Workflow, node: number | null, link: number | null) {
  if (wf.state && typeof wf.state === 'object') {
    const st = wf.state as Record<string, number>;
    if (node != null) st.lastNodeId = Math.max(st.lastNodeId ?? 0, node);
    if (link != null) st.lastLinkId = Math.max(st.lastLinkId ?? 0, link);
  } else {
    if (node != null) wf.last_node_id = Math.max(wf.last_node_id ?? 0, node);
    if (link != null) wf.last_link_id = Math.max(wf.last_link_id ?? 0, link);
  }
}

export function move(wf: Workflow, id: number, pos: [number, number]): Workflow {
  if (id === SUB_IN || id === SUB_OUT) {
    const k = id === SUB_IN ? 'inputNode' : 'outputNode', io = wf[k]!;
    return { ...wf, [k]: { ...io, bounding: [pos[0], pos[1], io.bounding[2], io.bounding[3]] } };
  }
  return { ...wf, nodes: wf.nodes.map(n => n.id === id ? { ...n, pos } : n) };
}

export function setWidget(wf: Workflow, id: number, index: number, value: unknown): Workflow {
  return {
    ...wf, nodes: wf.nodes.map(n => {
      if (n.id !== id) return n;
      const v = Array.isArray(n.widgets_values) ? [...n.widgets_values] : [];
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
  wf.links = withLinks(wf, links(wf).filter(x => x[0] !== linkId));
  if (!l) return wf;
  if (l[1] === SUB_IN) { const io = wf.inputs?.[l[2]]; if (io) io.linkIds = (io.linkIds ?? []).filter(x => x !== linkId); }
  if (l[3] === SUB_OUT) { const io = wf.outputs?.[l[4]]; if (io) io.linkIds = (io.linkIds ?? []).filter(x => x !== linkId); }
  const src = wf.nodes.find(n => n.id === l[1]), dst = wf.nodes.find(n => n.id === l[3]);
  const out = src?.outputs?.[l[2]];
  if (out) out.links = (out.links ?? []).filter(x => x !== linkId);
  const inp = dst?.inputs?.[l[4]];
  if (inp && inp.link === linkId) inp.link = null;
  return wf;
}

/** An output wired into an input (by name: a socket, or a widget's input; a subgraph's output: its index as
 * the name); what was wired there is undone. From SUB_IN: a subgraph's input (slot: its index). */
export function connect(wf0: Workflow, from: number, slot: number, to: number, input: string, def: NodeDef | undefined): Workflow {
  let wf = clone(wf0);
  const id = nextLink(wf);
  const type = from === SUB_IN ? String(wf.inputs?.[slot]?.type ?? '*') : String(nodeIn(wf, from).outputs?.[slot]?.type ?? '*');
  if (to === SUB_OUT) {
    const k = Number(input), io = wf.outputs?.[k];
    if (!io) return wf0;
    for (const old of io.linkIds ?? []) wf = disconnect(wf, old);
    wf.outputs![k].linkIds = [id];
    wf.links = withLinks(wf, [...links(wf), [id, from, slot, SUB_OUT, k, type]]);
  } else {
    const dst = nodeIn(wf, to);
    dst.inputs ??= [];
    let i = dst.inputs.findIndex(x => x.name === input);
    if (i >= 0 && dst.inputs[i].link != null) return connect(disconnect(wf, dst.inputs[i].link!), from, slot, to, input, def);
    if (i < 0) {  // a widget turned into an input
      const spec = def ? inputSpecs(def).find(([n]) => n === input)?.[1] : undefined;
      dst.inputs.push({ name: input, type: spec ? specType(spec) : '*', widget: { name: input }, link: null });
      i = dst.inputs.length - 1;
    }
    wf.links = withLinks(wf, [...links(wf), [id, from, slot, to, i, type]]);
    dst.inputs[i].link = id;
  }
  if (from === SUB_IN) { const io = wf.inputs![slot]; io.linkIds = [...(io.linkIds ?? []), id]; }
  else { const out = nodeIn(wf, from).outputs?.[slot]; if (out) out.links = [...(out.links ?? []), id]; }
  bump(wf, null, id);
  return wf;
}

/** Nodes deleted as ComfyUI does: what went through each (an input and an output of the same type) is linked
 * past it, so a chain stays whole. */
export function removeBridging(wf0: Workflow, ids: number[]): Workflow {
  const all = links(wf0), gone = new Set(ids), bridges: [number, number, number, string][] = [];
  for (const id of ids) {
    const ins = all.filter(l => l[3] === id && !gone.has(l[1])), outs = all.filter(l => l[1] === id && !gone.has(l[3]));
    for (const o of outs) {
      const i = ins.find(l => fits(l[5], o[5]));
      const to = wf0.nodes.find(n => n.id === o[3]), name = to?.inputs?.[o[4]]?.name;
      if (i && name != null && o[3] >= 0) bridges.push([i[1], i[2], o[3], name]);
    }
  }
  let wf = remove(wf0, ids);
  for (const [from, slot, to, name] of bridges) wf = connect(wf, from, slot, to, name, undefined);
  return wf;
}

export function remove(wf0: Workflow, ids: number[]): Workflow {
  let wf = wf0;
  for (const l of links(wf0)) if (ids.includes(l[1]) || ids.includes(l[3])) wf = disconnect(wf, l[0]);
  return { ...wf, nodes: wf.nodes.filter(n => !ids.includes(n.id)) };
}

/** A new node of a type, at a place, with its widgets at their defaults. */
export function add(wf0: Workflow, type: string, def: NodeDef, widgets: CanvasWidget[], pos: [number, number]): [Workflow, number] {
  const id = nextNode(wf0), wf = { ...wf0 };
  const own = widgets.filter(w => w.own).map(w => w.name), plain = widgets.filter(w => !w.own);
  const layout = withOwn(known(def, null, plain), def, own);  // a dynamic combo's first choice brings its own
  const values = layout.map(w => w.prompt && w.spec ? defaultOf(w.spec) ?? null
    : w.name === 'control_after_generate' ? (w.default ?? 'randomize') : w.name === 'upload' ? 'image' : '');
  const node: WfNode = {
    id, type, pos, size: [320, 60 + 26 * (inputSpecs(def).length + (def.output?.length ?? 0))], flags: {}, order: wf.nodes.length, mode: 0,
    inputs: socketsOf(def, values, plain).filter(x => !own.includes(x.name)).map(x => ({ ...x, link: null })),
    outputs: (def.output ?? []).map((t, i) => ({ name: def.output_name?.[i] ?? t, type: t, links: [], slot_index: i })),
    properties: { 'Node name for S&R': type }, widgets_values: values,
  };
  if (wf.state) wf.state = { ...wf.state };
  bump(wf, id, null);
  return [{ ...wf, nodes: [...wf.nodes, node] }, id];
}

export const empty = (): Workflow => ({ last_node_id: 0, last_link_id: 0, nodes: [], links: [], groups: [], config: {}, extra: {}, version: 0.4 });

// ---------------------------------------------------------------- "control after generate", as the page does once a job is queued
const CONTROL = ['fixed', 'increment', 'decrement', 'randomize'];

export function controlled(value: unknown, how: unknown, spec: Spec | null): unknown {
  if (how === 'fixed' || !CONTROL.includes(String(how))) return value;
  if (spec && specType(spec) === 'COMBO') {
    const opts = comboOptions(spec), i = opts.indexOf(value);
    if (!opts.length) return value;
    return opts[how === 'randomize' ? Math.floor(Math.random() * opts.length)
      : how === 'increment' ? Math.min(opts.length - 1, i + 1) : Math.max(0, i - 1)];
  }
  const o = spec ? specOpts(spec) : {}, min = o.min ?? 0, max = Math.min(o.max ?? SEED_MAX, SEED_MAX), step = o.step ?? 1;
  const v = Number(value) || 0;
  if (how === 'randomize') return Math.floor(min + Math.random() * (max - min));
  return Math.min(max, Math.max(min, how === 'increment' ? v + step : v - step));
}

/** The workflow after a run: values with "control after generate" moved on (new seed...), unless wired in. */
export function afterRun(wf: Workflow, defs: Record<string, NodeDef>, layouts: Record<string, CanvasWidget[]>): Workflow {
  const subs = wf.definitions?.subgraphs;  // a subgraph's nodes too (they run in each instance)
  return {
    ...wf, ...(subs && { definitions: { ...wf.definitions, subgraphs: subs.map(d => afterRun(d, defs, layouts)) } }),
    nodes: wf.nodes.map(n => {
      const v = n.widgets_values;
      if (!Array.isArray(v) || n.mode === MUTED || n.mode === BYPASSED) return n;
      const out = [...v];
      if (n.type === 'PrimitiveNode') {
        if (v.length > 1 && typeof v[0] === 'number') out[0] = controlled(v[0], v[1], null);
      } else {
        const layout = defs[n.type] ? layoutOf(defs[n.type], v, layouts[n.type] ?? [], n.inputs) : [];
        layout.forEach((w, i) => {
          if (w.name !== 'control_after_generate' || !w.control_of) return;
          const at = layout.findIndex(x => x.name === w.control_of);
          if (at < 0 || n.inputs?.some(x => x.name === w.control_of && x.link != null)) return;
          out[at] = controlled(v[at], v[i], layout[at].spec ?? null);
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
  let nid = nextNode(wf) - 1, lid = nextLink(wf) - 1;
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
  const all = wf.links.map(linkOf);
  for (const l of clip.links) {
    const from = ids.get(l[1]) ?? (keepInputs && wf.nodes.some(n => n.id === l[1]) ? l[1] : null), to = ids.get(l[3])!;
    if (from == null) continue;
    const src = wf.nodes.find(n => n.id === from)!, dst = wf.nodes.find(n => n.id === to)!, id = ++lid;
    if (!src.outputs?.[l[2]] || !dst.inputs?.[l[4]]) continue;
    all.push([id, from, l[2], to, l[4], l[5]]);
    dst.inputs[l[4]].link = id;
    src.outputs[l[2]].links = [...(src.outputs[l[2]].links ?? []), id];
  }
  wf.links = withLinks(wf, all);
  bump(wf, nid, lid);
  return [wf, made.map(n => n.id)];
}
