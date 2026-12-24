// The canvas's nodes: an engine node (inputs on the left, outputs on the right, then its widgets, then the
// images it made), a note, a reroute, a group's frame. Each widget that sets an input has its own socket, so
// a link can feed it instead.
import { AUDIO_FILE, VIDEO_FILE } from '../../lib/format';
import { memo, useEffect, useRef, useState, type ReactNode } from 'react';
import { Handle, NodeResizeControl, NodeResizer, Position, ResizeControlVariant, useUpdateNodeInternals, type NodeProps } from '@xyflow/react';
import { useCanvasNodes } from '../../api/queries';
import { Button, IconButton, showMenuAt, TextArea, toastError } from '../../ui';
import { BYPASSED, DYNAMIC_COMBO, inputSpecs, layoutOf, linkOf, MUTED, setNode, setValue, setWidget, specOpts, specType, wh, type CanvasWidget, type NodeDef, type Slot, type Spec, type SubIO, type WfNode, type Workflow } from './doc';
import { edit, useCanvas, type CanvasState } from './store';
import { enter, groupMenu, ioMenu, nodeMenu, toggleFlag } from './menus';
import { definitions, ioSpec, promoted, type Promoted } from './subgraph';
import { pickUpload, uploadFile } from './actions';
import { CONTROL, Controlled, PlainField, SpecField } from './Widget';
import { Filing, FILE_PREFIX } from './Filing';
import { MaskEditor } from './MaskEditor';
import { exec, view, type Media } from './media';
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
  const r = st.run?.state, k = exec(st, id), inner = (x: string | null | undefined) => !!x && (x === k || x.startsWith(k + ':'));
  if (!r) return st.run ? 'queued' : '';
  if (inner(r.error?.node)) return 'error';
  if (inner(r.node) && !r.finished) return 'running';
  return r.done.includes(k) ? 'done' : '';
};

type Ui = { images?: Media[]; gifs?: Media[]; video?: Media[]; audio?: Media[]; text?: unknown[] };
const VIDEO = VIDEO_FILE, AUDIO = AUDIO_FILE;

/** What a node showed after running: images, videos, sounds, texts. */
function Outputs({ id }: { id: number }) {
  const out = useCanvas(st => st.run?.state?.outputs[exec(st, id)]) as Ui | undefined;
  if (!out) return null;
  const media = [...out.images ?? [], ...out.gifs ?? [], ...out.video ?? [], ...out.audio ?? []];
  const texts = (out.text ?? []).map(t => typeof t === 'string' ? t : JSON.stringify(t));
  if (!media.length && !texts.length) return null;
  return <>
    {media.length > 0 && <div className={s.images}>{media.map(i => VIDEO.test(i.filename)
      ? <video key={i.filename} className="nodrag" src={view(i)} controls loop muted />
      : AUDIO.test(i.filename) ? <audio key={i.filename} className="nodrag" src={view(i)} controls />
      : <a key={i.filename} href={view(i)} target="_blank" rel="noopener" className="nodrag"><img src={view(i)} alt={i.filename} /></a>)}</div>}
    {texts.map((t, k) => <pre key={k} className={`${s.text} nodrag nowheel`}>{t}</pre>)}
  </>;
}

function Progress({ id }: { id: number }) {
  const p = useCanvas(st => st.run?.state?.node === exec(st, id) && !st.run.state.finished ? st.run.state.progress : null);
  return p ? <><div className={s.progress}><div style={{ width: `${100 * p.value / p.max}%` }} /></div><LivePreview step={p.value} /></> : null;
}

/** A node's title bar. A double click on the title's text renames it there; elsewhere on the bar it collapses or
 * expands the node (so does the dot at its start). */
function Head({ n, title, missing }: { n: WfNode; title: string; missing?: boolean }) {
  const shut = !!n.flags?.collapsed;
  const [naming, setNaming] = useState(false);
  const named = (t: string) => {
    setNaming(false);
    const v = t.trim();
    if (v && v !== title) edit(w => setNode(w, n.id, { title: v }));
  };
  return <header className={s.head} onDoubleClick={e => { if (!(e.target as Element).closest('button, input, [data-title]')) toggleFlag([n.id], 'collapsed'); }}>
    <button type="button" className={`nodrag ${s.fold}`} data-shut={shut || undefined} aria-label={shut ? 'Expand' : 'Collapse'} title={shut ? 'Expand' : 'Collapse'}
      onClick={() => toggleFlag([n.id], 'collapsed')} />
    {naming
      ? <input className={`nodrag ${s.titleEdit}`} aria-label="Title" defaultValue={title} autoFocus onFocus={e => e.currentTarget.select()}
          onBlur={e => named(e.currentTarget.value)}
          onKeyDown={e => { e.stopPropagation(); if (e.key === 'Enter') named(e.currentTarget.value); if (e.key === 'Escape') setNaming(false); }} />
      : <span className={s.title} data-title title={n.type} onDoubleClick={() => setNaming(true)}>{title}</span>}
    <span className={s.spring} />
    {missing && <span className="warn" title="This node is not installed">⚠</span>}
    {n.mode === MUTED && <span className={s.badge}>muted</span>}
    {n.mode === BYPASSED && <span className={s.badge}>bypass</span>}
    {!!n.flags?.pinned && <span className={s.badge}>pinned</span>}
    <IconButton className="nodrag" icon="⋯" label="Node menu" size="sm" onClick={e => showMenuAt(e.currentTarget, nodeMenu(n.id))} />
  </header>;
}

const TALL = 'comfyshelf_height';  // a height set here (a node is as tall as its content, or this when taller)
const GRIPS = ['top', 'right', 'bottom', 'left', 'top-left', 'top-right', 'bottom-left', 'bottom-right'] as const;

/** A node's box: its state (muted, bypassed, running...), its size and colours, and a grip on every side and
 * corner to resize it, selected or not. */
function Frame({ n, extra, onFile, children }: { n: WfNode; selected?: boolean; extra?: string; onFile?: (f: File) => void; children: React.ReactNode }) {
  const st = useCanvas(status(n.id));
  const tall = Number(n.properties?.[TALL]) || 0;
  const shut = !!n.flags?.collapsed, pinned = !!n.flags?.pinned;
  const cls = [s.node, extra, shut ? s.collapsed : tall > 0 && s.tall, n.mode === MUTED && s.muted, n.mode === BYPASSED && s.bypassed, st && s[st]].filter(Boolean).join(' ');
  const style = { width: nodeWidth(n), minHeight: shut ? undefined : tall || undefined, '--node-bg': n.bgcolor, '--node-head': n.color } as React.CSSProperties;
  const resize = (at: typeof GRIPS[number]) => (_: unknown, p: { x: number; y: number; width: number; height: number }) => edit(w => {
    const wide = at !== 'top' && at !== 'bottom', high = at !== 'left' && at !== 'right', [w0, h0] = wh(n.size);
    return setNode(w, n.id, {
      size: [wide ? Math.round(p.width) : w0, high ? Math.round(p.height) : h0],
      ...(at.includes('left') || at.includes('top') ? { pos: [Math.round(p.x), Math.round(p.y)] } : {}),
      ...(high ? { properties: { ...n.properties, [TALL]: Math.round(p.height) } } : {}),
    });
  }, `size:${n.id}`);
  const update = useUpdateNodeInternals();
  // shut or opened: its links' ends move with it. Not as it is first drawn: React Flow measures a new node itself, and
  // told again by every node of a large workflow, it redrew every link once for each node
  const drawn = useRef(false);
  useEffect(() => { if (drawn.current) update(String(n.id)); drawn.current = true; }, [shut, n.id, update]);
  if (shut) return <div className={cls} style={{ ...style, width: undefined }}>
    {Array.isArray(children) ? children.find(c => (c as { type?: unknown })?.type === Head) : children}
    {(n.inputs ?? []).map(x => <Handle key={'i' + x.name} type="target" position={Position.Left} id={`in:${x.name}`} className={`${s.socket} ${s.shutSocket}`}
      style={{ background: typeColor(x.type) }} isConnectable={false} />)}
    {(n.outputs ?? []).map((x, i) => <Handle key={'o' + i} type="source" position={Position.Right} id={`out:${i}`} className={`${s.socket} ${s.shutSocket}`}
      style={{ background: typeColor(x.type) }} isConnectable={false} />)}
  </div>;
  return <div className={cls} style={style}
    onDragOver={onFile ? e => { if (e.dataTransfer.types.includes('Files')) { e.preventDefault(); e.stopPropagation(); } } : undefined}
    onDrop={onFile ? e => { const f = e.dataTransfer.files[0]; if (f) { e.preventDefault(); e.stopPropagation(); onFile(f); } } : undefined}>
    {!pinned && !shut && GRIPS.map(at => <NodeResizeControl key={at} position={at} variant={at.includes('-') ? ResizeControlVariant.Handle : ResizeControlVariant.Line} minWidth={160} minHeight={40}
      autoScale={false} className={s.grip} shouldResize={() => true} onResize={resize(at)} />)}
    {children}
  </div>;
}

/** The running node's latest sampler preview: of the job this tab follows (another card may be running another). */
function LivePreview({ step }: { step: number }) {
  const [url, setUrl] = useState<string | null>(null);
  const job = useCanvas(st => st.run?.pid ?? '');
  // steps can come faster than answers (a slow machine, the page over a network): an answer still shows unless a
  // later one already has, or the job followed changed
  const at = useRef({ job: '', asked: 0, shown: 0 }), alive = useRef(true);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);
  useEffect(() => {
    const now = at.current;
    if (now.job !== job) Object.assign(now, { job, asked: 0, shown: 0 });
    const n = ++now.asked;
    fetch(`/api/comfy/preview?${new URLSearchParams({ job })}`, { cache: 'no-store' }).then(r => r.status === 200 ? r.blob() : null).then(b => {
      if (!b || !alive.current || now.job !== job || n < now.shown) return;
      now.shown = n;
      const made = URL.createObjectURL(b);
      setUrl(old => { if (old) URL.revokeObjectURL(old); return made; });
    }).catch(() => {});
  }, [step, job]);
  useEffect(() => () => { if (url) URL.revokeObjectURL(url); }, [url]);
  return url ? <div className={s.images}><img src={url} alt="Preview" /></div> : null;
}

/** A widget's file in the engine's input folder ("name", "sub/name", "name [output]"). */
const inputUrl = (v: string) => {
  const m = /^(.*?)(?: \[(input|output|temp)\])?$/.exec(v)!, path = m[1], at = path.lastIndexOf('/');
  return `/api/canvas/view?${new URLSearchParams({ filename: path.slice(at + 1), subfolder: at < 0 ? '' : path.slice(0, at), type: m[2] ?? 'input' })}`;
};

const set = (id: number, i: number) => (v: unknown) => edit(wf => setWidget(wf, id, i, v), `w:${id}:${i}`);

/** Rows of sockets: inputs on the left, outputs on the right. */
function Sockets({ ins, outs }: { ins: Slot[]; outs: Slot[] }) {
  const rows = Math.max(ins.length, outs.length);
  return <>{Array.from({ length: rows }, (_, i) => <div key={i} className={s.row}>
    {ins[i] ? <span className={s.in}><Socket kind="in" id={`in:${ins[i].name}`} type={ins[i].type} />{ins[i].label as string || ins[i].name}</span> : <span />}
    {outs[i] ? <span className={s.out}>{outs[i].label as string || outs[i].name}<Socket kind="out" id={`out:${i}`} type={outs[i].type} /></span> : <span />}
  </div>)}</>;
}

function EngineNode({ n, def, base, selected }: { n: WfNode; def: NodeDef; base: CanvasWidget[]; selected?: boolean }) {
  const values = Array.isArray(n.widgets_values) ? n.widgets_values : null;
  const layout = layoutOf(def, values, base);
  const set = (id: number, i: number) => (v: unknown) => edit(wf => setValue(wf, id, i, v, def, base), `w:${id}:${i}`);
  const widgetInputs = new Set(layout.map(w => w.input).filter(Boolean) as string[]);
  const linked = new Set((n.inputs ?? []).filter(x => x.link != null).map(x => x.name));
  const sockets = (n.inputs ?? []).filter(x => !widgetInputs.has(x.name));
  const outs = n.outputs ?? [];
  const up = layout.findIndex(w => w.name === 'upload'), file = up > 0 && values ? layout.findLastIndex((w, i) => i < up && !!w.input) : -1;
  const upload = file >= 0 ? (f: File) => uploadFile(f).then(name => set(n.id, file)(name), toastError) : undefined;
  const [masking, setMasking] = useState(false);
  const imageFile = upload && typeof values?.[file] === 'string' && values[file] && layout[file].spec && specOpts(layout[file].spec).image_upload
    ? values[file] as string : null;  // an image (not a video): its mask can be painted
  return <Frame n={n} selected={selected} onFile={upload}>
    <Head n={n} title={n.title || def.display_name || n.type} />
    <Sockets ins={sockets} outs={outs} />
    {values ? layout.map((w, i) => {
      if (w.name === 'control_filter_list') return null;
      if (w.name === 'upload') return upload && <div key={i} className={s.widget}><span /><span className={s.buttons}>
        <Button className="nodrag" size="compact-xs" onClick={() => pickUpload(upload)}>Upload...</Button>
        {imageFile && <Button className="nodrag" size="compact-xs" onClick={() => setMasking(true)}>Mask...</Button>}</span></div>;
      if (w.name === 'control_after_generate') return null;  // on its field's row (below)
      if (w.input === FILE_PREFIX && !linked.has(FILE_PREFIX)) return null;  // ComfyShelf files what it saves: Filing, below
      const spec = w.spec, next = layout[i + 1];
      const control = !!w.input && next?.name === 'control_after_generate' && next.control_of === w.input && !linked.has(w.input);
      const field = (el: ReactNode) => control ? <Controlled value={values[i + 1]} onChange={set(n.id, i + 1)}>{el}</Controlled> : el;
      if (w.page && !spec) return <div key={i} className={s.widget}><label>{w.name}</label><span className="muted">This field cannot be shown in ComfyShelf.</span></div>;
      return <div key={i} className={s.widget} data-linked={(w.input && linked.has(w.input)) || undefined}>
        {w.input && <Socket kind="in" id={`in:${w.input}`} type={spec ? specType(spec) : '*'} />}
        <label title={String((spec && specOpts(spec).tooltip) || w.name)}>{w.name.includes('.') ? w.name.split('.').pop() : w.name}</label>
        {w.input && linked.has(w.input) ? null : field(spec && specType(spec) !== DYNAMIC_COMBO
          ? <SpecField name={w.name} spec={spec} value={values[i]} onChange={set(n.id, i)} />
          : spec ? <SpecField name={w.name} spec={[(specOpts(spec).options ?? []).map((o: { key: string }) => o.key)]} value={values[i]} onChange={set(n.id, i)} />
          : <PlainField name={w.name} value={values[i]} onChange={set(n.id, i)} />)}
      </div>;
    }) : n.widgets_values ? <div className={s.note}>The fields of this node can only be edited in ComfyUI.</div> : null}
    {layout.some(w => w.input === FILE_PREFIX) && <Filing n={n} />}
    {upload && typeof values?.[file] === 'string' && values[file] && !linked.has(layout[file].input!) &&
      <div className={s.images}><img src={inputUrl(values[file] as string)} alt={values[file] as string} /></div>}
    <Progress id={n.id} />
    <Outputs id={n.id} />
    {imageFile && masking && <MaskEditor opened src={inputUrl(imageFile)} name={imageFile} onClose={() => setMasking(false)} onSaved={set(n.id, file)} />}
  </Frame>;
}

/** A node the engine doesn't have, or one only the page has (Set/Get, Primitive): its own sockets, its values as they are.
 *  reading: the engine's node types are on their way, and the node will be drawn with its real fields: until then its
 *  fields take no typing (a fieldset disabled), so nothing typed is lost when they are replaced. */
function PlainNode({ n, missing, defs, selected, reading }: { n: WfNode; missing: boolean; defs: Record<string, NodeDef> | undefined; selected?: boolean; reading?: boolean }) {
  const wf = useCanvas(x => n.type === 'PrimitiveNode' ? x.wf : null);
  const values = Array.isArray(n.widgets_values) ? n.widgets_values : [];
  const prim = wf && defs ? primitiveSpec(n, wf, defs) : null;
  return <Frame n={n} selected={selected}>
    <Head n={n} title={n.title || n.type} missing={missing} />
    <Sockets ins={n.inputs ?? []} outs={n.outputs ?? []} />
    <fieldset className={s.reading} disabled={reading} aria-busy={reading || undefined}>
    {values.map((v, i) => <div key={i} className={s.widget}>
      {prim && i === 0 ? (CONTROL.includes(String(values[1])) ? <Controlled value={values[1]} onChange={set(n.id, 1)}><SpecField name="value" spec={prim} value={v} onChange={set(n.id, i)} /></Controlled>
          : <SpecField name="value" spec={prim} value={v} onChange={set(n.id, i)} />)
        : prim && i === 1 && CONTROL.includes(String(v)) ? null
        : <PlainField name={`value ${i + 1}`} value={v} onChange={set(n.id, i)} />}
    </div>)}
    </fieldset>
    <Outputs id={n.id} />
  </Frame>;
}

/** A Primitive node takes the spec of the first widget it feeds. */
function primitiveSpec(n: WfNode, wf: Workflow, defs: Record<string, NodeDef>): Spec | null {
  const link = wf.links.map(linkOf).find(l => l[1] === n.id);
  if (!link) return null;
  const to = wf.nodes.find(x => x.id === link[3]), name = to?.inputs?.[link[4]]?.name, def = to && defs[to.type];
  return def && name ? inputSpecs(def).find(([k]) => k === name)?.[1] ?? null : null;
}

function NoteNode({ n, selected }: { n: WfNode; selected?: boolean }) {
  const v = Array.isArray(n.widgets_values) ? n.widgets_values[0] : '';
  return <Frame n={n} selected={selected} extra={s.noteNode}>
    <Head n={n} title={n.title || 'Note'} />
    <TextArea className="nodrag nowheel" size="xs" aria-label="note" autosize minRows={3} maxRows={20} value={String(v ?? '')} onChange={set(n.id, 0)} />
  </Frame>;
}

const nodeWidth = (n: WfNode) => Math.max(160, wh(n.size)[0]);

/** A subgraph placed here: its inputs and outputs as sockets, the inputs that set a widget inside as fields
 * (their values kept on the instance), and a way in. */
function SubgraphNode({ n, sub, selected }: { n: WfNode; sub: Workflow; selected?: boolean }) {
  const { data: info } = useCanvasNodes();
  const defs = info?.nodes as unknown as Record<string, NodeDef> | undefined;
  const values = Array.isArray(n.widgets_values) ? n.widgets_values : [], kept = promoted(n, sub);
  const asWidget = new Set(kept.flatMap(p => p.input ? [p.input] : []));
  const linked = new Set((n.inputs ?? []).filter(x => x.link != null).map(x => x.name));
  const specOf = (p: Promoted) => {
    if (p.input) return ioSpec(sub, (sub.inputs ?? []).findIndex(y => y.name === p.input), defs, info?.widgets);
    const inner = sub.nodes.find(x => x.id === p.node), d = inner && defs?.[inner.type];
    if (!inner || !d) return null;
    const layout = layoutOf(d, Array.isArray(inner.widgets_values) ? inner.widgets_values : null, info?.widgets[inner.type] ?? []);
    const at = layout.findIndex(w => w.name === p.name), spec = layout[at]?.spec;
    return spec ? { spec, value: Array.isArray(inner.widgets_values) ? inner.widgets_values[at] : undefined } : null;
  };
  return <Frame n={n} selected={selected} extra={s.subgraphNode}>
    <Head n={n} title={n.title || sub.name || 'Subgraph'} />
    <Sockets ins={(n.inputs ?? []).filter(i => !asWidget.has(i.name))} outs={n.outputs ?? []} />
    {kept.map(p => {
      if (p.name === FILE_PREFIX && !(p.input && linked.has(p.input))) return null;  // set inside, on the node that saves (Filing)
      const io = specOf(p), type = (sub.inputs ?? []).find(y => y.name === p.input)?.type ?? (io ? specType(io.spec) : '*');
      return <div key={p.index} className={s.widget} data-linked={(p.input && linked.has(p.input)) || undefined}>
        {p.input && <Socket kind="in" id={`in:${p.input}`} type={type} />}
        <label title={p.name}>{p.name}</label>
        {p.input && linked.has(p.input) ? null
          : io ? <SpecField name={p.name} spec={io.spec} value={values[p.index] ?? io.value} onChange={set(n.id, p.index)} />
          : <PlainField name={p.name} value={values[p.index]} onChange={set(n.id, p.index)} />}
      </div>;
    })}
    <div className={s.widget}><span /><Button className="nodrag" size="compact-xs" onClick={() => enter(n.id)}>Open</Button></div>
    <Progress id={n.id} />
  </Frame>;
}

/** A subgraph's inputs (its left edge) or outputs (its right edge), on its own canvas; the empty slot takes a link to make a new one. */
export const IONode = memo(function IONode({ data }: NodeProps) {
  const { kind, slots } = data as { kind: 'inputs' | 'outputs'; slots: SubIO[] };
  const inputs = kind === 'inputs';
  return <div className={`${s.node} ${s.ioNode}`}>
    <header className={s.head}><span className={s.title}>{inputs ? 'Inputs' : 'Outputs'}</span>
      {slots.length > 0 && <IconButton className="nodrag" icon="⋯" label={inputs ? 'Inputs menu' : 'Outputs menu'} size="sm" onClick={e => showMenuAt(e.currentTarget, ioMenu(kind))} />}</header>
    {[...slots, null].map((x, k) => <div key={k} className={s.row}>
      {inputs ? <span /> : <span className={s.in}><Socket kind="in" id={`in:${x ? k : 'new'}`} type={x?.type ?? '*'} />{x ? x.label || x.name : <i className="muted">new</i>}</span>}
      {inputs ? <span className={s.out}>{x ? x.label || x.name : <i className="muted">new</i>}<Socket kind="out" id={`out:${x ? k : 'new'}`} type={x?.type ?? '*'} /></span> : <span />}
    </div>)}
  </div>;
});

export const ComfyNode = memo(function ComfyNode({ data, selected }: NodeProps) {
  const { n } = data as NodeData;
  const { data: defs, isPending, fetchStatus } = useCanvasNodes();
  const reading = isPending && fetchStatus === 'fetching';  // the engine's node types on their way
  const sub = useCanvas(c => definitions(c.wf).get(n.type));
  const all = defs?.nodes as unknown as Record<string, NodeDef> | undefined;
  if (sub) return <SubgraphNode n={n} sub={sub} selected={selected} />;
  if (n.type === 'Note' || n.type === 'MarkdownNote') return <NoteNode n={n} selected={selected} />;
  const def = all?.[n.type];
  if (!def || n.type === 'PrimitiveNode') return <PlainNode n={n} defs={all} selected={selected} reading={reading} missing={!!all && !def && !['PrimitiveNode', 'SetNode', 'GetNode'].includes(n.type)} />;
  return <EngineNode n={n} def={def} base={defs!.widgets[n.type] ?? []} selected={selected} />;
});

export const RerouteNode = memo(function RerouteNode({ data }: NodeProps) {
  const { n } = data as NodeData;
  const t = n.outputs?.[0]?.type ?? n.inputs?.[0]?.type;
  return <div className={s.reroute} style={{ borderColor: typeColor(t) }}>
    <Socket kind="in" id={`in:${n.inputs?.[0]?.name ?? ''}`} type={t} />
    <Socket kind="out" id="out:0" type={t} />
  </div>;
});

export type GroupData = { i: number; title: string; color?: string; w: number; h: number };
const hex6 = (c: string) => /^#[0-9a-f]{3}$/i.test(c) ? '#' + [...c.slice(1)].map(x => x + x).join('') : c;

/** A group's title: a double click renames it there, as in ComfyUI. */
function GroupTitle({ i, title }: { i: number; title: string }) {
  const [naming, setNaming] = useState(false);
  const named = (t: string) => {
    setNaming(false);
    const v = t.trim();
    if (v && v !== title) edit(wf => ({ ...wf, groups: wf.groups!.map((g, k) => k === i ? { ...g, title: v } : g) }));
  };
  return naming
    ? <input className={`nodrag ${s.titleEdit}`} aria-label="Group title" defaultValue={title} autoFocus onFocus={e => e.currentTarget.select()}
        onBlur={e => named(e.currentTarget.value)}
        onKeyDown={e => { e.stopPropagation(); if (e.key === 'Enter') named(e.currentTarget.value); if (e.key === 'Escape') setNaming(false); }} />
    : <span onDoubleClick={() => setNaming(true)}>{title}</span>;
}

export const GroupNode = memo(function GroupNode({ data }: NodeProps) {
  const { i, title, color } = data as GroupData, c = hex6(color ?? '#3f789e');
  return <div className={s.group} style={{ width: '100%', height: '100%', background: c + '33', borderColor: c + '88' }}>
    <NodeResizer isVisible minWidth={120} minHeight={60} autoScale={false} lineClassName={s.groupGrip} handleClassName={s.groupGrip}
      onResizeEnd={(_, p) => edit(wf => ({ ...wf, groups: wf.groups!.map((g, k) => k === i ? { ...g, bounding: [p.x, p.y, Math.round(p.width), Math.round(p.height)] as [number, number, number, number] } : g) }))} />
    <div className={s.groupTitle} style={{ background: c + '66' }}>
      <GroupTitle i={i} title={title} />
      <IconButton className="nodrag" icon="⋯" label="Group menu" size="sm" onClick={e => showMenuAt(e.currentTarget, groupMenu(i))} />
    </div>
  </div>;
});
