// What a workflow needs that the engine lacks: node types (the packs that have them, from ComfyUI-Manager's map,
// added to the engine here) and model files (downloaded into the models folder: from the link the workflow
// carries for it, else from ComfyUI-Manager's list).
import { useEffect, useMemo, useState } from 'react';
import { Group } from '@mantine/core';
import { client, ok } from '../../api/client';
import { queryClient, useBuild, useCanvasNodes } from '../../api/queries';
import { ask, Button, Check, Code, Dialog, Hint, Link, Notice, ProgressBar, Table, Tag, toast, toastError } from '../../ui';
import { download, installPacks, short } from '../manager/actions';
import { BuildLog } from '../manager/BuildLog';
import { comboOptions, inputSpecs, specOpts, specType, VIRTUAL, type NodeDef, type WfNode, type Workflow } from './doc';
import { definitions } from './subgraph';
import { useCanvas } from './store';
import s from './Canvas.module.css';

interface File { node: string; input: string; value: string; url?: string; folder?: string }
type Packs = Record<string, { url: string; title: string }[]>;

/** Every node of the workflow, its subgraphs' too. */
const allNodes = (wf: Workflow): WfNode[] => [...wf.nodes, ...[...definitions(wf).values()].flatMap(d => d.nodes)];

function needs(wf: Workflow, defs: Record<string, NodeDef>, layouts: Record<string, { name: string; input: string | null }[]>) {
  const subs = definitions(wf), types = new Set<string>(), files: File[] = [];
  for (const n of allNodes(wf)) {
    if (VIRTUAL.has(n.type) || subs.has(n.type)) continue;
    const d = defs[n.type];
    if (!d) { types.add(n.type); continue; }
    const values = n.widgets_values;
    if (!Array.isArray(values)) continue;
    const specs = new Map(inputSpecs(d)), models = (n.properties?.models as { name: string; url: string; directory: string }[] | undefined) ?? [];
    (layouts[n.type] ?? []).forEach((w, i) => {
      const spec = w.input ? specs.get(w.input) : undefined, v = values[i];
      if (!spec || specType(spec) !== 'COMBO' || typeof v !== 'string' || !/\.(safetensors|ckpt|pt|pth|bin|gguf|sft|onnx)$/i.test(v)) return;
      const o = specOpts(spec);
      if (o.image_upload || o.remote || comboOptions(spec).includes(v) || n.inputs?.some(x => x.name === w.input && x.link != null)) return;
      const m = models.find(x => x.name === v || v.endsWith('/' + x.name));
      if (!files.some(f => f.value === v)) files.push({ node: n.type, input: w.input!, value: v, url: m?.url, folder: m?.directory });
    });
  }
  return { types: [...types].sort(), files };
}

type Phase = 'pick' | 'building' | 'starting' | 'done' | 'failed';

/** The engine's node definitions again, fresh (after it was rebuilt). */
const reloadNodes = () => queryClient.fetchQuery({ queryKey: ['canvas-nodes'], staleTime: 0,
  queryFn: () => ok(client.GET('/api/canvas/nodes', { params: { query: { fresh: true } } })) });

/** The packs that have the missing node types (one ticked per type), installed at a click: added, the engine
 * rebuilt and restarted, the node definitions reloaded; done when the workflow lacks none of them. */
function PacksFor({ types, onClose }: { types: string[]; onClose: () => void }) {
  const [found, setFound] = useState<Packs | null>(null), [error, setError] = useState('');
  const [picked, setPicked] = useState<Set<string>>(new Set()), [phase, setPhase] = useState<Phase>('pick'), [log, setLog] = useState(false);
  const { data: build } = useBuild();
  useEffect(() => {
    ok(client.POST('/api/manager/missing', { body: { types } })).then(f => {
      setFound(f);
      setPicked(new Set(Object.values(f).map(ps => ps[0]?.url).filter((u): u is string => !!u)));
    }, e => setError(String(e.message)));
  }, [types]);
  useEffect(() => {  // the build ended
    if (phase === 'building' && build?.running === false && build.ok != null) setPhase(build.ok ? 'starting' : 'failed');
  }, [phase, build?.running, build?.ok]);
  useEffect(() => {  // then the engine restarts: wait for it to answer with the new nodes
    if (phase !== 'starting') return;
    let tries = 0;
    const t = setInterval(async () => {
      const d = await reloadNodes().catch(() => null);
      if (d && types.every(x => x in d.nodes)) { clearInterval(t); setPhase('done'); toast('Installed'); onClose(); }
      else if (++tries > 60) { clearInterval(t); setPhase('done'); }
    }, 3000);
    return () => clearInterval(t);
  }, [phase]);  // eslint-disable-line react-hooks/exhaustive-deps
  const packs = new Map<string, { title: string; types: string[] }>();
  for (const [t, ps] of Object.entries(found ?? {})) for (const p of ps) packs.set(p.url, { title: p.title, types: [...(packs.get(p.url)?.types ?? []), t] });
  const none = types.filter(t => found && !found[t]?.length);
  const install = async () => {
    if (!await ask({ title: `Install ${picked.size} pack${picked.size === 1 ? '' : 's'}?`, message: 'The engine restarts with them: running jobs stop.', action: 'Install' })) return;
    try { setPhase('building'); await installPacks([...picked]); } catch (e) { setPhase('pick'); toastError(e); }
  };
  const busy = phase === 'building' || phase === 'starting';
  return <>
    {error && <Notice>{error}</Notice>}
    {!found && !error && <Hint>Looking them up...</Hint>}
    <Table><tbody>{[...packs].map(([url, p]) => <tr key={url}>
      <td style={{ width: 1 }}><Check aria-label={p.title} checked={picked.has(url)} disabled={busy}
        onChange={on => setPicked(x => { const n = new Set(x); if (on) n.add(url); else n.delete(url); return n; })} /></td>
      <td><Link href={url}>{p.title}</Link><Hint>{short(url)}</Hint></td>
      <td className={s.typesCell}>{p.types.join(', ')}</td>
    </tr>)}</tbody></Table>
    {none.length > 0 && <Hint mt="sm">In no known pack: {none.join(', ')}</Hint>}
    {phase === 'failed' && <Notice>The install failed</Notice>}
    {phase === 'done' && <Notice tone="warn">The engine still lacks some: see its log in the Manager</Notice>}
    <Group justify="flex-end" mt="md">
      {busy && <span className={s.installing}>{phase === 'starting' ? 'Starting the engine' : `Installing: ${build?.step ?? 'starting'}`}...<ProgressBar w={80} value={100} animated /></span>}
      {(busy || phase === 'failed') && <Button onClick={() => setLog(true)}>Log</Button>}
      <Button tone="primary" disabled={!picked.size || busy} onClick={install}>{picked.size ? `Install ${picked.size}` : 'Install'}</Button>
    </Group>
    <BuildLog opened={log} onClose={() => setLog(false)} />
  </>;
}

function Files({ files }: { files: File[] }) {
  return <Table><tbody>{files.map(f => <tr key={f.value}>
    <td><Code>{f.value}</Code><Hint>{f.node} · {f.input}</Hint></td>
    <td style={{ textAlign: 'right' }}>{f.url
      ? <Button size="xs" onClick={() => download(f.url!, f.folder || 'checkpoints', f.value.split('/').pop())}>Download to {f.folder}</Button>
      : <Tag tone="info" title="The workflow has no link for it: find it in the Manager's models">no link</Tag>}</td>
  </tr>)}</tbody></Table>;
}

/** A line over the canvas when the workflow needs what the engine lacks, opening what to do about it. */
export function MissingBar() {
  const wf = useCanvas(c => c.wf);
  const { data } = useCanvasNodes();
  const [open, setOpen] = useState<'nodes' | 'files' | null>(null);
  const need = useMemo(() => data ? needs(wf, data.nodes as unknown as Record<string, NodeDef>, data.widgets) : { types: [], files: [] }, [wf, data]);
  if (!need.types.length && !need.files.length) return null;
  return <div className={s.missing}>
    {need.types.length > 0 && <span><b>{need.types.length}</b> node type{need.types.length === 1 ? '' : 's'} missing <Button size="compact-xs" onClick={() => setOpen('nodes')}>Install...</Button></span>}
    {need.files.length > 0 && <span><b>{need.files.length}</b> model{need.files.length === 1 ? '' : 's'} missing <Button size="compact-xs" onClick={() => setOpen('files')}>Get them...</Button></span>}
    <Dialog opened={open === 'nodes'} onClose={() => setOpen(null)} title="Missing nodes" subtitle={need.types.join(', ')} size={760}>
      {open === 'nodes' && <PacksFor types={need.types} onClose={() => setOpen(null)} />}
    </Dialog>
    <Dialog opened={open === 'files'} onClose={() => setOpen(null)} title="Missing models" size={760}>
      <Files files={need.files} />
    </Dialog>
  </div>;
}
