// What a workflow needs that the engine lacks: node types (the packs that have them, from ComfyUI-Manager's map,
// installed from here) and model files (one you have instead, the workflow's own link, one found in the model
// sources, or a link you give; nothing is downloaded without a click).
import { useEffect, useMemo, useState } from 'react';
import { Group } from '@mantine/core';
import { client, ok } from '../../api/client';
import { queryClient, useBuild, useCanvasNodes, useDownloads } from '../../api/queries';
import { ask, askText, Button, Check, Code, Dialog, Dropdown, Hint, Link, Notice, ProgressBar, Table, toast, toastError } from '../../ui';
import { download, installPacks, short } from '../manager/actions';
import { BuildLog } from '../manager/BuildLog';
import { ModelSearch } from '../manager/ModelSearch';
import { folderOf } from './modelFolders';
import { comboOptions, inputSpecs, specOpts, specType, VIRTUAL, type NodeDef, type WfNode, type Workflow } from './doc';
import { definitions, swapValue } from './subgraph';
import { edit, useCanvas } from './store';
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

/** One missing model: use one you have (the input's list), download the workflow's own link for it, find one in the
 * model sources, or give a link. A download is used once it's there (the node definitions reloaded). */
function FileRow({ f, have }: { f: File; have: string[] }) {
  const [finding, setFinding] = useState(false), [q, setQ] = useState(f.value.split('/').pop()!.replace(/\.[^.]+$/, ''));
  const { data: dl } = useDownloads();
  const folder = folderOf(f.node, f.input) ?? f.folder;
  const get = (url: string, into: string, name: string) => {
    void download(url, into, name);
    if (name !== f.value) edit(g => swapValue(g, f.value, name), 'model');
  };
  const byLink = async () => {
    const url = await askText({ title: 'Download from a link', action: 'Download', input: { label: 'URL', value: 'https://' } });
    if (url?.startsWith('https://')) get(url, folder || 'checkpoints', decodeURIComponent(url.split('?')[0].split('/').pop() || f.value));
  };
  const going = dl?.find(d => (d.state === 'downloading' || d.state === 'queued') && f.value.endsWith(d.filename));
  return <>
    <tr>
      <td><Code>{f.value}</Code><Hint>{f.node} · {f.input}</Hint></td>
      <td className={s.fileActions}>{going ? <span className={s.installing}>Downloading<ProgressBar w={100} value={going.total ? 100 * going.done / going.total : 0} /></span> : <>
        {have.length > 0 && <Dropdown size="xs" w={200} placeholder="Use one you have" searchable aria-label={`Instead of ${f.value}`}
          data={have} value={null} onChange={v => v && edit(g => swapValue(g, f.value, v), 'model')} />}
        {f.url && <Button size="xs" tone="primary" title={f.url} onClick={() => get(f.url!, f.folder || folder || 'checkpoints', f.value.split('/').pop()!)}>Download</Button>}
        <Button size="xs" onClick={() => setFinding(x => !x)}>Find...</Button>
        <Button size="xs" onClick={byLink}>Link...</Button>
      </>}</td>
    </tr>
    {finding && <tr><td colSpan={2}><ModelSearch q={q} setQ={setQ} autoFocus
      action={m => <Button size="xs" onClick={() => { get(m.url, folder ?? m.folder, m.filename); setFinding(false); }}>Use</Button>} /></td></tr>}
  </>;
}

function Files({ files, defs }: { files: File[]; defs: Record<string, NodeDef> }) {
  const { data: dl } = useDownloads();
  const done = dl?.filter(d => d.state === 'done').length ?? 0;
  useEffect(() => { if (done) void reloadNodes(); }, [done]);  // a download finished: the loaders list it now
  const have = (f: File) => { const spec = new Map(inputSpecs(defs[f.node])).get(f.input); return spec ? comboOptions(spec).map(String) : []; };
  return <Table><tbody>{files.map(f => <FileRow key={f.value} f={f} have={have(f)} />)}</tbody></Table>;
}

/** A line over the canvas when the workflow needs what the engine lacks, opening what to do about it. */
export function MissingBar() {
  const wf = useCanvas(c => c.wf);
  const { data } = useCanvasNodes();
  const [open, setOpen] = useState<'nodes' | 'files' | null>(null);
  const need = useMemo(() => data ? needs(wf, data.nodes as unknown as Record<string, NodeDef>, data.widgets) : { types: [], files: [] }, [wf, data]);
  const offer = useCanvas(c => c.needs);
  useEffect(() => {  // a template just opened: what it lacks, offered at once (nodes first: models wait on them)
    if (offer && data) setOpen(need.types.length ? 'nodes' : need.files.length ? 'files' : null);
  }, [offer, data]);  // eslint-disable-line react-hooks/exhaustive-deps
  if (!need.types.length && !need.files.length) return null;
  return <div className={s.missing}>
    {need.types.length > 0 && <span><b>{need.types.length}</b> node type{need.types.length === 1 ? '' : 's'} missing <Button size="compact-xs" onClick={() => setOpen('nodes')}>Install...</Button></span>}
    {need.files.length > 0 && <span><b>{need.files.length}</b> model{need.files.length === 1 ? '' : 's'} missing <Button size="compact-xs" onClick={() => setOpen('files')}>Get...</Button></span>}
    <Dialog opened={open === 'nodes'} onClose={() => setOpen(null)} title="Missing nodes" subtitle={need.types.join(', ')} size={760}>
      {open === 'nodes' && <PacksFor types={need.types} onClose={() => setOpen(null)} />}
    </Dialog>
    <Dialog opened={open === 'files'} onClose={() => setOpen(null)} title="Missing models" size={1000}>
      <Files files={need.files} defs={data?.nodes as unknown as Record<string, NodeDef>} />
    </Dialog>
  </div>;
}
