// The Workflows tab: ComfyShelf's workflows per model family, what each needs that ComfyUI doesn't have
// (Download, or pick which of your files it is), the optional LoRAs, and the families not installed.
import { matches, useToolSearch } from '../../app/tools';
import { Group, Paper, Text, Title } from '../../ui';
import { client, ok } from '../../api/client';
import { refresh, useWorkflows } from '../../api/queries';
import type { FamilyWorkflows, ShelfWorkflow } from '../../api/types';
import { natural } from '../../lib/format';
import { Button, Code, Notice, SectionTitle, ComfySelect, TabView, Table, toastError } from '../../ui';
import { GetFile } from '../downloads/GetFile';
import s from './WorkflowsView.module.css';

const Ok = () => <span className="ok">✓</span>, Warn = () => <span className="warn">⚠</span>;

function UseMine({ have, onPick }: { have: string[]; onPick: (f: string) => void }) {
  return <ComfySelect size="xs" w={260} placeholder="Use an installed file" data={have} value={null} onChange={onPick} />;
}

const save = (fn: () => Promise<unknown>) => fn().then(() => refresh.workflows()).catch(toastError);

function WorkflowRow({ f, w }: { f: FamilyWorkflows; w: ShelfWorkflow }) {
  return <div className={s.row}>
    <b>{w.name}</b> <Text span size="xs" c="dimmed">{w.kind}{w.kind ? ` · ${w.models} model${w.models === 1 ? '' : 's'}` : ''}</Text>{' '}
    {w.error ? <><Warn /> {w.error}</> : !w.missing.length && w.models ? <Ok /> : null}
    {w.missing.map(m => <Group key={m.node + m.key} gap={8} mt={4} className={s.miss}><Warn /> {m.kind} <Code>{m.file}</Code> missing · <GetFile url={m.url} folder={m.folder} file={m.file} />
      <UseMine have={m.have} onPick={use => save(() => ok(client.PUT('/api/workflows/file', { body: { family: f.family, name: w.name, node: m.node, key: m.key, use } })))} /></Group>)}
  </div>;
}

export function WorkflowsView() {
  const { data: o, error, refetch, isFetching } = useWorkflows();
  const key = (f: FamilyWorkflows) => f.label.replace(/[.\-_]/g, ' ');  // A-Z, numbers as numbers: Flux, Flux.2, Flux.2 Klein, Flux 3
  const az = (o?.families || []).slice().sort((a, b) => natural(key(a), key(b)));
  const q = useToolSearch();  // searched: the families whose name, workflows or LoRAs match
  const hit = (f: FamilyWorkflows) => matches(q, f.label, ...(f.workflows ?? []).map(w => w.name), ...(f.loras ?? []).map(l => l.label));
  const used = az.filter(f => f.models && hit(f)), unused = az.filter(f => !f.models && hit(f));
  return <TabView tools={<>
    {o && (o.folder ? <Text size="sm">Workflows folder <Code>{o.folder}</Code></Text> : <span className="warn">The workflows folder was not found.</span>)}
    <span style={{ flex: 1 }} /><Button size="compact-sm" loading={isFetching} onClick={() => refetch()}>Reload</Button></>}>
    {error && <Notice>{String((error as Error).message)}</Notice>}
    {used.map(f => <Paper key={f.family} className={s.family} withBorder>
      <Title order={4} className={s.h}>{f.attention ? <Warn /> : <Ok />} {f.label}{f.note && <Text span size="sm" c="dimmed"> {f.note}</Text>}
        <Text span size="sm" c="dimmed"> {f.models} model{f.models === 1 ? '' : 's'}</Text></Title>
      {f.workflows?.length ? f.workflows.map(w => <WorkflowRow key={w.name} f={f} w={w} />) : <div className={s.row}><Warn /> no workflow</div>}
      {!!f.loras?.length && <div className={s.row}>LoRAs: {f.loras.map(l => l.file ? <span key={l.key}><Ok /> {l.label} </span>
        : <Group key={l.key} gap={8} mt={4} className={s.miss}><Warn /> {l.label} <Code>{l.wanted}</Code> missing · <GetFile url={l.url} folder="loras" file={l.wanted} />
          <UseMine have={l.have} onPick={use => save(() => ok(client.PUT('/api/workflows/lora', { body: { wanted: l.wanted, use } })))} /></Group>)}</div>}
    </Paper>)}
    {unused.length > 0 && <>
      <SectionTitle apart>Not installed</SectionTitle>
      <Table><tbody>{unused.map(f => <tr key={f.family}>
        <td><b>{f.label}</b>{f.note && <Text span size="sm" c="dimmed"> {f.note}</Text>}</td>
        <td className="muted">{f.recipes?.join(', ')}</td>
        <td><Code>{f.get?.file}</Code></td>
        <td>{f.get && <GetFile url={f.get.url} folder={f.get.folder} file={f.get.file.split('/').pop()!} />}</td>
      </tr>)}</tbody></Table>
    </>}
  </TabView>;
}
