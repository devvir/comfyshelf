// What a workflow needs that the engine lacks: node types (the packs that have them, from ComfyUI-Manager's map,
// installed from here) and model files (one you have instead, the workflow's own link, one found in the model
// sources, or a link you give; nothing is downloaded without a click).
import { useEffect, useMemo, useState } from 'react';
import { useCanvasNodes, useDownloads } from '../../api/queries';
import { askText, Button, Code, Dialog, ComfySelect, Group, Hint, ProgressBar, Table } from '../../ui';
import { download } from '../manager/actions';
import { ModelSearch } from '../manager/ModelSearch';
import { PacksFor } from '../manager/PacksFor';
import { folderOf } from './modelFolders';
import { comboOptions, inputSpecs, specOpts, specType, VIRTUAL, type NodeDef, type WfNode, type Workflow } from './doc';
import { definitions, promoted, promotedTarget, swapValue } from './subgraph';
import { edit, useCanvas } from './store';
import s from './Canvas.module.css';

interface File { node: string; input: string; value: string; url?: string; folder?: string }

/** Every node of the workflow, its subgraphs' too. */
const allNodes = (wf: Workflow): WfNode[] => [...wf.nodes, ...[...definitions(wf).values()].flatMap(d => d.nodes)];

type Layouts = Record<string, { name: string; input: string | null }[]>;

/** What a workflow needs that the engine lacks: node types, and model files (those it has are left out). */
export function needs(wf: Workflow, defs: Record<string, NodeDef>, layouts: Layouts) {
  const all = modelsOf(wf, defs, layouts);
  return { types: all.types, files: all.files.filter(f => !f.here) };
}

/** The node types a workflow uses that the engine lacks, and every model file it names: with the workflow's own
 * download link and folder, and whether the engine has it (here). One rule for the Missing bar and the template pages. */
export function modelsOf(wf: Workflow, defs: Record<string, NodeDef>, layouts: Layouts) {
  const subs = definitions(wf), types = new Set<string>(), files: (File & { here: boolean })[] = [];
  const consider = (n: WfNode, input: string, v: unknown) => {
    const spec = new Map(inputSpecs(defs[n.type])).get(input);
    if (!spec || specType(spec) !== 'COMBO' || typeof v !== 'string' || !/\.(safetensors|ckpt|pt|pth|bin|gguf|sft|onnx)$/i.test(v)) return;
    const o = specOpts(spec), models = (n.properties?.models as { name: string; url: string; directory: string }[] | undefined) ?? [];
    if (o.image_upload || o.remote) return;
    const m = models.find(x => x.name === v || v.endsWith('/' + x.name));
    const name = v.split('/').pop()!.toLowerCase(), options = comboOptions(spec).map(String);  // here: at this path, or by name in another folder (its family's)
    const here = options.includes(v) || options.some(o => o.split('/').pop()!.toLowerCase() === name);
    if (!files.some(f => f.value === v)) files.push({ node: n.type, input, value: v, url: m?.url, folder: m?.directory, here });
  };
  for (const n of allNodes(wf)) {
    if (VIRTUAL.has(n.type)) continue;
    const def = subs.get(n.type);
    if (def) {  // a model chosen on the instance, for a loader inside
      for (const p of promoted(n, def)) {
        const t = promotedTarget(def, p);
        if (t && defs[t.node.type] && Array.isArray(n.widgets_values)) consider(t.node, t.input, n.widgets_values[p.index]);
      }
      continue;
    }
    if (!defs[n.type]) { types.add(n.type); continue; }
    const values = n.widgets_values;
    if (!Array.isArray(values)) continue;
    (layouts[n.type] ?? []).forEach((w, i) => {
      if (w.input && !n.inputs?.some(x => x.name === w.input && x.link != null)) consider(n, w.input, values[i]);
    });
  }
  return { types: [...types].sort(), files };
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
      <td><div className={s.fileActions}>{going ? <span className={s.installing}>Downloading<ProgressBar w={100} value={going.total ? 100 * going.done / going.total : 0} /></span> : <>
        {have.length > 0 && <ComfySelect size="xs" w={200} placeholder="Use one you have" aria-label={`Instead of ${f.value}`}
          data={have} value={null} onChange={v => v && edit(g => swapValue(g, f.value, v), 'model')} />}
        {f.url && <Button size="xs" tone="primary" title={f.url} onClick={() => get(f.url!, f.folder || folder || 'checkpoints', f.value.split('/').pop()!)}>Download</Button>}
        <Button size="xs" onClick={() => setFinding(x => !x)}>Find...</Button>
        <Button size="xs" onClick={byLink}>Link...</Button>
      </>}</div></td>
    </tr>
    {finding && <tr><td colSpan={2}><ModelSearch q={q} setQ={setQ} autoFocus
      action={m => <Button size="xs" onClick={() => { get(m.url, folder ?? m.folder, m.filename); setFinding(false); }}>Use</Button>} /></td></tr>}
  </>;
}

function Files({ files, defs }: { files: File[]; defs: Record<string, NodeDef> }) {
  const { data: dl } = useDownloads();
  const going = (f: File) => dl?.some(d => (d.state === 'downloading' || d.state === 'queued') && f.value.split('/').pop() === d.filename);
  const ready = files.filter(f => f.url && !going(f));  // the workflow says where to get these: all at once
  const all = () => { for (const f of ready) void download(f.url!, f.folder || folderOf(f.node, f.input) || 'checkpoints', f.value.split('/').pop()!); };
  const have = (f: File) => { const spec = new Map(inputSpecs(defs[f.node])).get(f.input); return spec ? comboOptions(spec).map(String) : []; };
  return <>
    <Group gap="sm" justify="space-between" mb="xs">
      <Hint>The workflow runs once these files are in. Download them, or use files you have.</Hint>
      {ready.length > 1 && <Button size="xs" tone="primary" onClick={all}>Download all ({ready.length})</Button>}
    </Group>
    <Table><tbody>{files.map(f => <FileRow key={f.value} f={f} have={have(f)} />)}</tbody></Table>
  </>;
}

/** A line over the canvas when the workflow needs what the engine lacks, opening what to do about it. */
export function MissingBar() {
  const wf = useCanvas(c => c.wf);
  const { data } = useCanvasNodes();
  const [open, setOpen] = useState<'nodes' | 'files' | null>(null);
  const need = useMemo(() => data ? needs(wf, data.nodes as unknown as Record<string, NodeDef>, data.widgets) : { types: [], files: [] }, [wf, data]);
  const offer = useCanvas(c => c.needs);
  const { data: dl } = useDownloads();  // what is on its way already: the top bar's Downloads shows how far
  const downloading = need.files.filter(f => dl?.some(d => (d.state === 'downloading' || d.state === 'queued') && f.value.split('/').pop() === d.filename)).length;
  useEffect(() => {  // a template just opened: what it lacks, offered at once (nodes first: models wait on them)
    if (offer && data) setOpen(need.types.length ? 'nodes' : need.files.length ? 'files' : null);
  }, [offer, data]);  // eslint-disable-line react-hooks/exhaustive-deps
  if (!need.types.length && !need.files.length) return null;
  return <div className={s.missing}>
    {need.types.length > 0 && <span><b>{need.types.length}</b> node type{need.types.length === 1 ? '' : 's'} missing <Button size="compact-xs" onClick={() => setOpen('nodes')}>Install...</Button></span>}
    {need.files.length > 0 && <span>{downloading === need.files.length
      ? <><b>{need.files.length}</b> model{need.files.length === 1 ? '' : 's'} downloading</>
      : <><b>{need.files.length}</b> model{need.files.length === 1 ? '' : 's'} missing{downloading > 0 && `, ${downloading} downloading`}</>} <Button size="compact-xs" onClick={() => setOpen('files')}>{downloading === need.files.length ? 'Show' : 'Get...'}</Button></span>}
    <Dialog opened={open === 'nodes'} onClose={() => setOpen(null)} title="Missing nodes" subtitle={need.types.join(', ')} size={760}>
      {open === 'nodes' && <PacksFor types={need.types} onClose={() => setOpen(null)} />}
    </Dialog>
    <Dialog opened={open === 'files'} onClose={() => setOpen(null)} title="Missing models" size={1000}>
      <Files files={need.files} defs={data?.nodes as unknown as Record<string, NodeDef>} />
    </Dialog>
  </div>;
}
