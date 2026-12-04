// The Manager tab: the engine's node packs (added, updated, removed, found in ComfyUI-Manager's list), models
// (found and downloaded into your models folder), ComfyUI's release; changes are applied by rebuilding the engine.
// Import brings in a ComfyUI install (models, images, workflows, inputs, node packs): the builder runs ./shelf import.
import { type ReactNode, useEffect, useState } from 'react';
import { Group } from '@mantine/core';
import { queryClient, useBuild, useDownloads, useEngine, useModelCatalog, usePackCatalog, useReleases } from '../../api/queries';
import type { components } from '../../api/schema';
import { Button, Code, Dialog, Dropdown, Hint, KeyValues, Link, Notice, ProgressBar, SectionTitle, Segmented, TabView, Table, Tag, TextBlock, TextField } from '../../ui';
import { addPack, addPackByUrl, apply, bringIn, cancelDownload, download, freeMemory, removePack, setRelease, short, updatePack } from './actions';
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import s from './ManagerView.module.css';

type Section = 'packs' | 'models' | 'comfyui' | 'import';
type Check = components['schemas']['ImportCheck'];
type Pending = components['schemas']['Pending'];

const changes = (p: Pending | undefined) => !p ? 0 : p.added.length + p.removed.length + p.changed.length + (p.comfyui ? 1 : 0);
const size = (n: number) => n >= 1 << 30 ? `${(n / (1 << 30)).toFixed(2)} GB` : `${(n / (1 << 20)).toFixed(0)} MB`;

const TASK: Record<string, [string, string]> = { build: ['Rebuilding the engine', 'Engine build'], import: ['Bringing in ComfyUI', 'Import'] };
const task = (t: string | null | undefined) => TASK[t ?? 'build'] ?? TASK.build;

function BuildLog({ opened, onClose }: { opened: boolean; onClose: () => void }) {
  const { data: b } = useBuild();
  return <Dialog opened={opened} onClose={onClose} title={task(b?.task)[1]} subtitle={b?.running ? b.step ?? '' : b?.ok ? 'done' : b?.ok === false ? 'failed' : ''} size={900}>
    <TextBlock maxHeight="65vh">{b?.log.length ? b.log.join('\n') : 'No build yet'}</TextBlock>
  </Dialog>;
}

function Changes({ p }: { p: Pending }) {
  return <Notice tone="info" title={`${changes(p)} change${changes(p) === 1 ? '' : 's'} to apply`}>
    <ul className={s.changes}>
      {p.comfyui && <li>ComfyUI {p.comfyui[0] ?? '?'} → {p.comfyui[1]}</li>}
      {p.added.map(u => <li key={u}>+ {short(u)}</li>)}
      {p.changed.map(u => <li key={u}>↻ {short(u)}</li>)}
      {p.removed.map(u => <li key={u}>− {short(u)}</li>)}
    </ul>
  </Notice>;
}

function Packs() {
  const { data: build } = useBuild();
  const { data: e } = useEngine(!!build?.running);
  const [q, setQ] = useState('');
  const { data: found, error, isFetching } = usePackCatalog(q);
  const added = new Set(e?.pending.added ?? []);
  return <>
    <SectionTitle apart extra={<Button size="xs" onClick={addPackByUrl}>Add by URL...</Button>}>In the engine</SectionTitle>
    <Table>
      <tbody>
        {e?.packs.map(p => <tr key={p.url}>
          <td><Link href={p.url}>{p.dir}</Link>{p.notes.length > 0 && <Hint>{p.notes.join(' · ')}</Hint>}</td>
          <td><Code>{p.commit.slice(0, 10)}</Code></td>
          <td>{added.has(p.url) ? <Tag tone="info">to apply</Tag> : p.loaded ? <Tag>loaded</Tag> : e.running.up ? <Tag title="The engine has no nodes from it: see the engine's log">not loaded</Tag> : null}</td>
          <td className={s.actions}><Button size="xs" onClick={() => updatePack(p.url)}>Update</Button> <Button size="xs" tone="danger" onClick={() => removePack(p.url)}>Remove</Button></td>
        </tr>)}
        {e && !e.packs.length && <tr><td className="muted">None</td></tr>}
      </tbody>
    </Table>
    <SectionTitle>Find packs</SectionTitle>
    <TextField placeholder="Search ComfyUI-Manager's list" value={q} onChange={setQ} w={420} />
    {error ? <Notice>{String((error as Error).message)}</Notice> : <Table className={s.found} data-loading={isFetching || undefined}>
      <tbody>{found?.map(p => <tr key={p.url}>
        <td><Link href={p.url}>{p.title}</Link><Hint>{p.author}</Hint></td>
        <td className={s.desc}>{p.description}</td>
        <td className={s.actions}>{p.added ? <Tag>added</Tag> : <Button size="xs" onClick={() => addPack(p.url, p.title)}>Add</Button>}</td>
      </tr>)}</tbody>
    </Table>}
  </>;
}

const FOLDERS = ['checkpoints', 'loras', 'vae', 'diffusion_models', 'text_encoders', 'clip_vision', 'controlnet', 'upscale_models', 'embeddings',
  'ipadapter', 'ultralytics/bbox', 'ultralytics/segm', 'sams', 'vae_approx'];

function FromUrl({ opened, onClose }: { opened: boolean; onClose: () => void }) {
  const [url, setUrl] = useState(''), [folder, setFolder] = useState('checkpoints'), [name, setName] = useState('');
  return <Dialog opened={opened} onClose={onClose} title="Download a model" size={560}>
    <TextField label="URL" placeholder="https://huggingface.co/.../model.safetensors" value={url} onChange={setUrl} data-autofocus />
    <Dropdown label="Folder" searchable data={FOLDERS} value={folder} onChange={setFolder} mt="sm" />
    <TextField label="File name" placeholder="as in the URL" value={name} onChange={setName} mt="sm" />
    <Group justify="flex-end" mt="md"><Button onClick={onClose}>Cancel</Button>
      <Button tone="primary" disabled={!url.startsWith('https://')} onClick={() => { void download(url, folder, name || undefined); onClose(); }}>Download</Button></Group>
  </Dialog>;
}

function Models() {
  const [q, setQ] = useState(''), [byUrl, setByUrl] = useState(false);
  const { data: found, error, isFetching } = useModelCatalog(q);
  const { data: dl } = useDownloads();
  return <>
    <SectionTitle apart extra={<Button size="xs" onClick={() => setByUrl(true)}>Download from URL...</Button>}>Downloads</SectionTitle>
    <Table>
      <tbody>
        {dl?.map(d => <tr key={d.id}>
          <td><Code>{d.folder}/{d.filename}</Code></td>
          <td className={s.progress}>{d.state === 'downloading' ? <><ProgressBar value={d.total ? 100 * d.done / d.total : 0} />
            <Hint>{size(d.done)}{d.total ? ` of ${size(d.total)}` : ''}</Hint></> : <span className={d.state === 'failed' ? 'bad' : d.state === 'done' ? 'ok' : 'muted'}>{d.state}{d.error ? `: ${d.error}` : ''}</span>}</td>
          <td className={s.actions}>{(d.state === 'downloading' || d.state === 'queued') && <Button size="xs" onClick={() => cancelDownload(d.id)}>Cancel</Button>}</td>
        </tr>)}
        {!dl?.length && <tr><td className="muted">None yet</td></tr>}
      </tbody>
    </Table>
    <SectionTitle>Find models</SectionTitle>
    <TextField placeholder="Search ComfyUI-Manager's list" value={q} onChange={setQ} w={420} />
    {error ? <Notice>{String((error as Error).message)}</Notice> : <Table className={s.found} data-loading={isFetching || undefined}>
      <tbody>{found?.map(m => <tr key={m.url + m.filename}>
        <td>{m.name}<Hint>{[m.type, m.base, m.size].filter(Boolean).join(' · ')}</Hint></td>
        <td className={s.desc}>{m.description}</td>
        <td><Code>{m.folder}</Code></td>
        <td className={s.actions}><Button size="xs" onClick={() => download(m.url, m.folder, m.filename)}>Download</Button></td>
      </tr>)}</tbody>
    </Table>}
    <FromUrl opened={byUrl} onClose={() => setByUrl(false)} />
  </>;
}

function ComfyUI() {
  const { data: build } = useBuild();
  const { data: e } = useEngine(!!build?.running);
  const { data: rel, error } = useReleases(true);
  const [pick, setPick] = useState<string | null>(null), [log, setLog] = useState(false);
  return <>
    <SectionTitle>ComfyUI</SectionTitle>
    <KeyValues rows={[['Release', e?.comfyui ?? '?'], ['Running', e?.running.up ? e.running.version ?? '?' : 'not running']]} />
    <Group mt="md" gap="sm">
      <Dropdown w={220} placeholder="Another release" data={rel ?? []} value={pick} onChange={setPick} aria-label="Release" />
      <Button disabled={!pick || pick === e?.comfyui} onClick={() => pick && setRelease(pick)}>Use it</Button>
    </Group>
    {error && <Notice tone="warn">{String((error as Error).message)}</Notice>}
    <SectionTitle>Engine</SectionTitle>
    <Group gap="sm"><Button onClick={() => setLog(true)}>Engine log</Button><Button onClick={freeMemory}>Free memory</Button></Group>
    <EngineLog opened={log} onClose={() => setLog(false)} />
  </>;
}

const files = (n: number | null | undefined, size: string | null | undefined) => `${n ?? 0} files${size ? `, ${size}` : ''}`;

function Place({ what, mode, pick, onPick, free }: { what: string; mode: string; pick: 'copy' | 'use'; onPick: (v: 'copy' | 'use') => void; free?: string | null }) {
  if (mode === 'link') return <span>linked (same disk)</span>;
  return <Group gap="xs"><Segmented<'copy' | 'use'> size="xs" aria-label={what} data={[['copy', 'Copy here'], ['use', 'Use in place']]} value={pick} onChange={onPick} />
    {pick === 'copy' && free && <Hint>{free} free here</Hint>}</Group>;
}

function Import() {
  const { data: build } = useBuild();
  const [folder, setFolder] = useState(''), [c, setC] = useState<Check | null>(null), [checking, setChecking] = useState(false), [err, setErr] = useState('');
  const [models, setModels] = useState<'copy' | 'use'>('copy'), [images, setImages] = useState<'copy' | 'use'>('copy');
  const check = async () => {
    setChecking(true); setErr(''); setC(null);
    try { setC(await ok(client.GET('/api/manager/import', { params: { query: { folder } } }))); } catch (e) { setErr(String((e as Error).message)); }
    setChecking(false);
  };
  const rows: [string, ReactNode][] = c?.comfyui ? [
    ['Models', c.models === 'none' ? 'none' : <Group gap="sm">{files(c.models_files, c.models_size)}<Place what="Models" mode={c.models} pick={models} onPick={setModels} free={c.free} /></Group>],
    ['Images', c.images === 'none' ? 'none' : <Group gap="sm">{files(c.images_files, c.images_size)}<Place what="Images" mode={c.images} pick={images} onPick={setImages} free={c.free} /></Group>],
    ['Workflows', String(c.workflows)],
    ['Node packs', String(c.packs)],
  ] : [];
  return <>
    <SectionTitle>Bring in a ComfyUI</SectionTitle>
    <Group gap="sm" align="flex-end">
      <TextField label="ComfyUI folder" placeholder="/home/you/ComfyUI" value={folder} onChange={v => { setFolder(v); setC(null); }} onCommit={() => folder.startsWith('/') && !c && !checking && check()} w={420} />
      <Button loading={checking} disabled={!folder.startsWith('/')} onClick={check}>Check</Button>
    </Group>
    {err && <Notice tone="warn">{err}</Notice>}
    {c && !c.comfyui && <Notice tone="warn">Not a ComfyUI folder</Notice>}
    {c?.comfyui && <>
      <KeyValues rows={rows} />
      <Group mt="md"><Button tone="primary" disabled={!!build?.running} onClick={() => bringIn(folder, models, images)}>Bring in</Button></Group>
    </>}
  </>;
}

function EngineLog({ opened, onClose }: { opened: boolean; onClose: () => void }) {
  const { data, error, refetch, isFetching } = useQuery({ queryKey: ['engine-log'], queryFn: () => ok(client.GET('/api/manager/engine-log')), enabled: opened, staleTime: 0 });
  return <Dialog opened={opened} onClose={onClose} title="Engine log" size={1000}>
    <Group mb="sm"><Button size="xs" loading={isFetching} onClick={() => refetch()}>Refresh</Button></Group>
    <TextBlock maxHeight="65vh">{error ? String((error as Error).message) : data?.text.split('\n').slice(-600).join('\n') ?? ''}</TextBlock>
  </Dialog>;
}

export function ManagerView() {
  const [tab, setTab] = useState<Section>('packs'), [log, setLog] = useState(false);
  const { data: build } = useBuild();
  const { data: e } = useEngine(!!build?.running);
  const running = !!build?.running;
  useEffect(() => { if (!running) queryClient.invalidateQueries({ queryKey: ['engine'] }); }, [running]);  // a build ended: what runs now
  const n = changes(e?.pending);
  return <TabView tools={<>
    <Segmented<Section> data={[['packs', 'Node packs'], ['models', 'Models'], ['comfyui', 'ComfyUI'], ['import', 'Import']]} value={tab} onChange={setTab} />
    <span style={{ flex: 1 }} />
    {build?.running ? <span className={s.state}>{task(build.task)[0]}: {build.step}...<ProgressBar w={80} value={100} animated /></span>
      : build?.ok === false ? <span className="bad">{build.task === 'import' ? 'The import failed' : 'The last build failed'}</span>
      : build?.ok && build.task === 'import' ? <span className="ok">Brought in</span> : null}
    {(build?.log.length ?? 0) > 0 && <Button onClick={() => setLog(true)}>{build?.task === 'import' ? 'Import log' : 'Build log'}</Button>}
    <Button tone="primary" disabled={!n || !!build?.running} onClick={apply}>{n ? `Apply ${n} change${n === 1 ? '' : 's'}` : 'Apply'}</Button>
  </>}>
    {e && n > 0 && <Changes p={e.pending} />}
    {tab === 'packs' ? <Packs /> : tab === 'models' ? <Models /> : tab === 'comfyui' ? <ComfyUI /> : <Import />}
    <BuildLog opened={log} onClose={() => setLog(false)} />
  </TabView>;
}
