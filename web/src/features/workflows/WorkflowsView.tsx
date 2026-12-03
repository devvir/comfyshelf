// The Workflows tab: ComfyShelf's workflows per model family, what each needs that ComfyUI doesn't have
// (download link, or pick which of your files it is), the optional LoRAs, and the families not installed.
import { Alert, Anchor, Button, Code, Group, Paper, Text, Title } from '@mantine/core';
import { put } from '../../api/client';
import { refresh, useWorkflows } from '../../api/queries';
import type { FamilyWorkflows, ShelfWorkflow } from '../../api/types';
import { natural } from '../../lib/format';
import { TabView, tab } from '../../components/TabView';
import { toastError } from '../../components/notify';
import s from './WorkflowsView.module.css';
import { SearchSelect } from '../../components/SearchSelect';

const Ok = () => <span className="ok">✓</span>, Warn = () => <span className="warn">⚠</span>;

/** A download link; when its file name says nothing (diffusion_pytorch_model.safetensors), what to save it as. */
function Download({ url, folder, file }: { url: string | null; folder: string | null; file: string }) {
  if (!url) return null;
  const path = url.split('?')[0];
  return <><Anchor href={url} target="_blank" rel="noopener" c="sky.4">download</Anchor>
    {file && path.endsWith('.safetensors') && !path.endsWith('/' + file) && <> as <Code>{file}</Code></>}{folder && <> to models/{folder}</>}</>;
}

function UseMine({ have, onPick }: { have: string[]; onPick: (f: string) => void }) {
  return <SearchSelect size="xs" w={260} placeholder="or use one of yours…" data={have} value={null} onChange={v => v && onPick(v)} />;
}

const save = (fn: () => Promise<unknown>) => fn().then(() => refresh.workflows()).catch(toastError);

function WorkflowRow({ f, w }: { f: FamilyWorkflows; w: ShelfWorkflow }) {
  return <div className={s.row}>
    <b>{w.name}</b> <Text span size="xs" c="dimmed">{w.kind}{w.kind ? ` · ${w.models} model${w.models === 1 ? '' : 's'}` : ''}</Text>{' '}
    {w.error ? <><Warn /> {w.error}</> : !w.missing.length && w.models ? <Ok /> : null}
    {w.missing.map(m => <Group key={m.node + m.key} gap={8} mt={4} className={s.miss}><Warn /> {m.kind} <Code>{m.file}</Code> missing · <Download url={m.url} folder={m.folder} file={m.file} />
      <UseMine have={m.have} onPick={use => save(() => put('/api/workflows/file', { family: f.family, name: w.name, node: m.node, key: m.key, use }))} /></Group>)}
  </div>;
}

export function WorkflowsView() {
  const { data: o, error, refetch, isFetching } = useWorkflows();
  const key = (f: FamilyWorkflows) => f.label.replace(/[.\-_]/g, ' ');  // A-Z, numbers as numbers: Flux, Flux.2, Flux.2 Klein, Flux 3
  const az = (o?.families || []).slice().sort((a, b) => natural(key(a), key(b)));
  const used = az.filter(f => f.models), unused = az.filter(f => !f.models);
  return <TabView tools={<>
    {o && (o.folder ? <Text size="sm">In <Code>{o.folder}</Code>: edit one in ComfyUI and export (API) over it</Text> : <span className="warn">Set COMFYUI_DIR</span>)}
    <span style={{ flex: 1 }} /><Button size="compact-sm" loading={isFetching} onClick={() => refetch()}>Reload</Button></>}>
    {error && <Alert color="red">{String((error as Error).message)}</Alert>}
    {used.map(f => <Paper key={f.family} className={s.family} withBorder>
      <Title order={4} className={s.h}>{f.attention ? <Warn /> : <Ok />} {f.label}{f.note && <Text span size="sm" c="dimmed"> {f.note}</Text>}
        <Text span size="sm" c="dimmed"> {f.models} model{f.models === 1 ? '' : 's'}</Text></Title>
      {f.workflows?.length ? f.workflows.map(w => <WorkflowRow key={w.name} f={f} w={w} />) : <div className={s.row}><Warn /> no workflow</div>}
      {!!f.loras?.length && <div className={s.row}>LoRAs: {f.loras.map(l => l.file ? <span key={l.key}><Ok /> {l.label} </span>
        : <Group key={l.key} gap={8} mt={4} className={s.miss}><Warn /> {l.label} <Code>{l.wanted}</Code> missing · <Download url={l.url} folder="loras" file={l.wanted} />
          <UseMine have={l.have} onPick={use => save(() => put('/api/workflows/lora', { wanted: l.wanted, use }))} /></Group>)}</div>}
    </Paper>)}
    {unused.length > 0 && <>
      <h3 className={tab.title}>Not installed <span style={{ textTransform: 'none', letterSpacing: 0 }}>· models go in a <Code>{'<Family>'}/</Code> subfolder</span></h3>
      <table className={tab.list}><tbody>{unused.map(f => <tr key={f.family}>
        <td><b>{f.label}</b>{f.note && <Text span size="sm" c="dimmed"> {f.note}</Text>}</td>
        <td className="muted">{f.recipes?.join(', ')}</td>
        <td>{f.get?.url ? <Anchor href={f.get.url} target="_blank" rel="noopener" c="sky.4">{f.get.file}</Anchor> : <Code>{f.get?.file}</Code>}</td>
      </tr>)}</tbody></table>
    </>}
  </TabView>;
}
