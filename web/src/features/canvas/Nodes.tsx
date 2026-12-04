// The canvas's nodes: an engine node (inputs on the left, outputs on the right, then its widgets, then the
// images it made), a note, a reroute, a group's frame. Each widget that sets an input has its own socket, so
// a link can feed it instead.
import { memo } from 'react';
import { Handle, Position, type NodeProps } from '@xyflow/react';
import { useCanvasNodes } from '../../api/queries';
import { IconButton, showMenuAt, TextArea } from '../../ui';
import { BYPASSED, inputSpecs, linkOf, MUTED, setWidget, type CanvasWidget, type NodeDef, type Slot, type Spec, type WfNode, type Workflow } from './doc';
import { edit, useCanvas, type CanvasState } from './store';
import { nodeMenu } from './menus';
import { ControlField, PlainField, SpecField } from './Widget';
import s from './Canvas.module.css';

const COLORS: Record<string, string> = {
  MODEL: '#b39ddb', CLIP: '#ffd500', VAE: '#ff6e6e', CONDITIONING: '#ffa931', LATENT: '#ff9cf9', IMAGE: '#64b5f6', MASK: '#81c784',
  CLIP_VISION: '#a8dadc', CLIP_VISION_OUTPUT: '#ad7452', CONTROL_NET: '#00d78d', STYLE_MODEL: '#c2ffae', UPSCALE_MODEL: '#9b8dd1',
  INT: '#6fc1d8', FLOAT: '#8fd88f', STRING: '#e0c080', BOOLEAN: '#d08fd8', COMBO: '#a0a0a0', NOISE: '#b0b0b0', SAMPLER: '#ecb4b4', SIGMAS: '#cdffcd',
};
export const typeColor = (t: unknown) => COLORS[String(t ?? '').split(',')[0].toUpperCase()] ?? '#9aa3b0';

export type NodeData = { n: WfNode };

function Socket({ kind, id, type }: { kind: 'in' | 'out'; id: string; type: unknown }) {
  return <Handle type={kind === 'in' ? 'target' : 'source'} position={kind === 'in' ? Position.Left : Position.Right} id={id}
    className={s.socket} style={{ background: typeColor(type) }} />;
}

const status = (id: number) => (st: CanvasState) => {
  const r = st.run?.state, k = String(id);
  if (!r) return st.run ? 'queued' : '';
  if (r.error?.node === k) return 'error';
  if (r.node === k && !r.finished) return 'running';
  return r.done.includes(k) ? 'done' : '';
};

type Images = { images?: { filename: string; subfolder?: string; type?: string }[] };
const view = (i: NonNullable<Images['images']>[number]) =>
  `/api/canvas/view?${new URLSearchParams({ filename: i.filename, subfolder: i.subfolder ?? '', type: i.type ?? 'output' })}`;

function Outputs({ id }: { id: number }) {
  const out = useCanvas(st => st.run?.state?.outputs[String(id)]) as Images | undefined;
  if (!out?.images?.length) return null;
  return <div className={s.images}>{out.images.map(i => <a key={i.filename} href={view(i)} target="_blank" rel="noopener" className="nodrag">
    <img src={view(i)} alt={i.filename} /></a>)}</div>;
}

function Progress({ id }: { id: number }) {
  const p = useCanvas(st => st.run?.state?.node === String(id) ? st.run.state.progress : null);
  return p ? <div className={s.progress}><div style={{ width: `${100 * p.value / p.max}%` }} /></div> : null;
}

function Head({ n, title, missing }: { n: WfNode; title: string; missing?: boolean }) {
  return <header className={s.head}>
    <span className={s.title} title={n.type}>{title}</span>
    {missing && <span className="warn" title="Not on the engine">⚠</span>}
    {n.mode === MUTED && <span className={s.badge}>muted</span>}
    {n.mode === BYPASSED && <span className={s.badge}>bypass</span>}
    <IconButton className="nodrag" icon="⋯" label="Node menu" size="sm" onClick={e => showMenuAt(e.currentTarget, nodeMenu(n.id))} />
  </header>;
}

function shell(n: WfNode, st: string, extra = '') {
  return [s.node, extra, n.mode === MUTED && s.muted, n.mode === BYPASSED && s.bypassed, st && s[st]].filter(Boolean).join(' ');
}

const set = (id: number, i: number) => (v: unknown) => edit(wf => setWidget(wf, id, i, v), `w:${id}:${i}`);

/** Rows of sockets: inputs on the left, outputs on the right. */
function Sockets({ ins, outs }: { ins: Slot[]; outs: Slot[] }) {
  const rows = Math.max(ins.length, outs.length);
  return <>{Array.from({ length: rows }, (_, i) => <div key={i} className={s.row}>
    {ins[i] ? <span className={s.in}><Socket kind="in" id={`in:${ins[i].name}`} type={ins[i].type} />{ins[i].label as string || ins[i].name}</span> : <span />}
    {outs[i] ? <span className={s.out}>{outs[i].label as string || outs[i].name}<Socket kind="out" id={`out:${i}`} type={outs[i].type} /></span> : <span />}
  </div>)}</>;
}

function EngineNode({ n, def, layout }: { n: WfNode; def: NodeDef; layout: CanvasWidget[] }) {
  const st = useCanvas(status(n.id));
  const specs = new Map(inputSpecs(def)), values = Array.isArray(n.widgets_values) ? n.widgets_values : null;
  const widgetInputs = new Set(layout.map(w => w.input).filter(Boolean) as string[]);
  const linked = new Set((n.inputs ?? []).filter(x => x.link != null).map(x => x.name));
  const sockets = (n.inputs ?? []).filter(x => !widgetInputs.has(x.name));
  const outs = n.outputs ?? [];
  return <div className={shell(n, st)} style={{ width: wf_w(n) }}>
    <Head n={n} title={n.title || def.display_name || n.type} />
    <Sockets ins={sockets} outs={outs} />
    {values ? layout.map((w, i) => {
      if (w.name === 'control_filter_list' || w.name === 'upload') return null;
      if (w.name === 'control_after_generate') return w.control_of && linked.has(w.control_of) ? null
        : <div key={i} className={s.widget}><label>control</label><ControlField value={values[i]} onChange={set(n.id, i)} /></div>;
      const spec = specs.get(w.input!) as Spec;
      return <div key={i} className={s.widget}>
        <Socket kind="in" id={`in:${w.input}`} type={spec ? (Array.isArray(spec[0]) ? 'COMBO' : spec[0]) : '*'} />
        <label title={w.name}>{w.name}</label>
        {linked.has(w.input!) ? <span className="muted">linked</span> : spec ? <SpecField name={w.name} spec={spec} value={values[i]} onChange={set(n.id, i)} /> : null}
      </div>;
    }) : n.widgets_values ? <div className={s.note}>Widgets of its pack's page: not editable here</div> : null}
    <Progress id={n.id} />
    <Outputs id={n.id} />
  </div>;
}

/** A node the engine doesn't have, or one only the page has (Set/Get, Primitive): its own sockets, its values as they are. */
function PlainNode({ n, missing, defs }: { n: WfNode; missing: boolean; defs: Record<string, NodeDef> | undefined }) {
  const st = useCanvas(status(n.id));
  const wf = useCanvas(x => n.type === 'PrimitiveNode' ? x.wf : null);
  const values = Array.isArray(n.widgets_values) ? n.widgets_values : [];
  const prim = wf && defs ? primitiveSpec(n, wf, defs) : null;
  return <div className={shell(n, st)} style={{ width: wf_w(n) }}>
    <Head n={n} title={n.title || n.type} missing={missing} />
    <Sockets ins={n.inputs ?? []} outs={n.outputs ?? []} />
    {values.map((v, i) => <div key={i} className={s.widget}>
      {prim && i === 0 ? <SpecField name="value" spec={prim} value={v} onChange={set(n.id, i)} />
        : prim && i === 1 && typeof v === 'string' && ['fixed', 'increment', 'decrement', 'randomize'].includes(v) ? <><label>control</label><ControlField value={v} onChange={set(n.id, i)} /></>
        : <PlainField name={`value ${i + 1}`} value={v} onChange={set(n.id, i)} />}
    </div>)}
    <Outputs id={n.id} />
  </div>;
}

/** A Primitive node takes the spec of the first widget it feeds. */
function primitiveSpec(n: WfNode, wf: Workflow, defs: Record<string, NodeDef>): Spec | null {
  const link = wf.links.map(linkOf).find(l => l[1] === n.id);
  if (!link) return null;
  const to = wf.nodes.find(x => x.id === link[3]), name = to?.inputs?.[link[4]]?.name, def = to && defs[to.type];
  return def && name ? inputSpecs(def).find(([k]) => k === name)?.[1] ?? null : null;
}

function NoteNode({ n }: { n: WfNode }) {
  const v = Array.isArray(n.widgets_values) ? n.widgets_values[0] : '';
  return <div className={`${s.node} ${s.noteNode}`} style={{ width: wf_w(n) }}>
    <Head n={n} title={n.title || 'Note'} />
    <TextArea className="nodrag nowheel" size="xs" aria-label="note" autosize minRows={3} maxRows={20} value={String(v ?? '')} onChange={set(n.id, 0)} />
  </div>;
}

function wf_w(n: WfNode) { const sz = n.size; return Math.max(160, Array.isArray(sz) ? sz[0] : (sz as Record<string, number> | undefined)?.[0] ?? 300); }

export const ComfyNode = memo(function ComfyNode({ data }: NodeProps) {
  const { n } = data as NodeData;
  const { data: defs } = useCanvasNodes();
  const all = defs?.nodes as unknown as Record<string, NodeDef> | undefined;
  if (n.type === 'Note' || n.type === 'MarkdownNote') return <NoteNode n={n} />;
  const def = all?.[n.type];
  if (!def || n.type === 'PrimitiveNode') return <PlainNode n={n} defs={all} missing={!!all && !def && !['PrimitiveNode', 'SetNode', 'GetNode'].includes(n.type)} />;
  return <EngineNode n={n} def={def} layout={defs!.widgets[n.type] ?? []} />;
});

export const RerouteNode = memo(function RerouteNode({ data }: NodeProps) {
  const { n } = data as NodeData;
  const t = n.outputs?.[0]?.type ?? n.inputs?.[0]?.type;
  return <div className={s.reroute} style={{ borderColor: typeColor(t) }}>
    <Socket kind="in" id={`in:${n.inputs?.[0]?.name ?? ''}`} type={t} />
    <Socket kind="out" id="out:0" type={t} />
  </div>;
});

export const GroupNode = memo(function GroupNode({ data }: NodeProps) {
  const { title, color, w, h } = data as { title: string; color?: string; w: number; h: number };
  return <div className={s.group} style={{ width: w, height: h, background: (color ?? '#3f789e') + '33', borderColor: (color ?? '#3f789e') + '88' }}>
    <div className={s.groupTitle} style={{ background: (color ?? '#3f789e') + '66' }}>{title}</div>
  </div>;
});
