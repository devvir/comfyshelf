// The Manager tab: the engine's node packs (added, updated, removed, found in ComfyUI-Manager's list), models
// (found and downloaded into your models folder), ComfyUI's release; changes are applied by rebuilding the engine.
// Import brings in a ComfyUI install (models, images, workflows, inputs, node packs): the builder runs ./shelf import.
import { matches, useToolSearch } from '../../app/tools';
import { DownloadEnd, removeDownload } from '../downloads/DownloadEnd';
import { active, DownloadProgress, held, pauseAll, resumeAll } from '../downloads/pausing';
import { K } from '../../api/keys';
import { useEffect, useState } from 'react';
import { Group } from '../../ui';
import { SAFETY, queryClient, useBuild, useDownloads, useEngine, usePackCatalog, useReleases } from '../../api/queries';
import { useEvent } from '../../lib/events';
import type { components } from '../../api/schema';
import { Button, Code, Dialog, Dropdown, Hint, KeyValues, Link, Notice, ProgressBar, SectionTitle, TabView, Table, Tag, TextBlock, TextField } from '../../ui';
import { Cards } from './Cards';
import { ModelSearch } from './ModelSearch';
import { QueueImport } from './QueueImport';
import { ShelfImport } from './ShelfImport';
import { ImportRows } from './ImportRows';
import { BuildLog, task } from './BuildLog';
import { addPack, addPackByUrl, apply, bringIn, download, engineDo, freeMemory, removePack, setRelease, short, updatePack } from './actions';
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import s from './ManagerView.module.css';
import { plural } from '../../lib/format';

type Check = components['schemas']['ImportCheck'];
type Pending = components['schemas']['Pending'];

const changes = (p: Pending | undefined) => !p ? 0 : p.added.length + p.removed.length + p.changed.length + (p.comfyui ? 1 : 0);
const size = (n: number) => n >= 1 << 30 ? `${(n / (1 << 30)).toFixed(2)} GB` : `${(n / (1 << 20)).toFixed(0)} MB`;

/** What Apply would change (in its question). */
function Changes({ p }: { p: Pending }) {
  return <ul className={s.changes}>
      {p.comfyui && <li>ComfyUI {p.comfyui[0] ?? '?'} → {p.comfyui[1]}</li>}
      {p.added.map(u => <li key={u}>+ {short(u)}</li>)}
      {p.changed.map(u => <li key={u}>↻ {short(u)}</li>)}
      {p.removed.map(u => <li key={u}>− {short(u)}</li>)}
    </ul>;
}

function Packs() {
  const { data: build } = useBuild();
  const { data: e } = useEngine(!!build?.running);
  const [q, setQ] = useState('');
  const { data: found, error, isFetching } = usePackCatalog(q);
  const added = new Set(e?.pending.added ?? []);
  const tq = useToolSearch();  // the Tools search narrows the packs in the engine; Find packs searches ComfyUI-Manager's list
  const packs = e?.packs.filter(p => matches(tq, p.dir, p.url, p.notes.join(' '))), local = (e?.local ?? []).filter(d => matches(tq, d));
  return <>
    <SectionTitle apart extra={<Button size="xs" onClick={addPackByUrl}>Add by URL...</Button>}>In the engine</SectionTitle>
    <Table stacked>
      <tbody>
        {packs?.map(p => <tr key={p.url}>
          <td><Link href={p.url}>{p.dir}</Link>{p.notes.length > 0 && <Hint>{p.notes.join(' · ')}</Hint>}</td>
          <td><Code>{p.commit.slice(0, 10)}</Code></td>
          <td>{added.has(p.url) ? <Tag tone="info">to apply</Tag> : p.loaded ? <Tag>loaded</Tag> : e?.running.up ? <Tag title="No nodes loaded. See the build log.">not loaded</Tag> : null}</td>
          <td className={s.actions} data-end><Button size="xs" onClick={() => updatePack(p.url)}>Update</Button> <Button size="xs" tone="danger" onClick={() => removePack(p.url)}>Remove</Button></td>
        </tr>)}
        {e && !packs?.length && <tr><td className="muted">{tq && e.packs.length ? 'No pack matches the search.' : 'None'}</td></tr>}
      </tbody>
    </Table>
    {!!local.length && e && <>
      <SectionTitle>Yours (custom_nodes/)</SectionTitle>
      <Table stacked><tbody>{local.map(d => <tr key={d}>
        <td>{d}</td>
        <td>{e.running.dirs.includes(d) ? <Tag>loaded</Tag> : <Tag tone="info">to apply</Tag>}</td>
      </tr>)}</tbody></Table>
    </>}
    <SectionTitle>Find packs</SectionTitle>
    <TextField placeholder="Search ComfyUI-Manager's list" value={q} onChange={setQ} w={420} maw="100%" />
    {error ? <Notice>{String((error as Error).message)}</Notice> : <Table stacked className={s.found} data-loading={isFetching || undefined}>
      <tbody>{found?.map(p => <tr key={p.url}>
        <td><Link href={p.url}>{p.title}</Link><Hint>{p.author}</Hint></td>
        <td className={s.desc} data-row>{p.description}</td>
        <td className={s.actions} data-end>{p.added ? <Tag>added</Tag> : <Button size="xs" onClick={() => addPack(p.url, p.title)}>Add</Button>}</td>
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
    <TextField label="File name" placeholder="File name" value={name} onChange={setName} mt="sm" />
    <Group justify="flex-end" mt="md"><Button onClick={onClose}>Cancel</Button>
      <Button tone="primary" disabled={!url.startsWith('https://')} onClick={() => { void download(url, folder, name || undefined); onClose(); }}>Download</Button></Group>
  </Dialog>;
}

function Models() {
  const [q, setQ] = useState(''), [byUrl, setByUrl] = useState(false);
  const { data: every } = useDownloads();
  const tq = useToolSearch(), dl = every?.filter(d => matches(tq, d.filename, d.folder));  // the Tools search narrows the downloads
  return <>
    <SectionTitle apart extra={<Group gap={6}>{dl?.some(active) ? <Button size="xs" onClick={() => void pauseAll()}>Pause all</Button>
      : dl?.some(d => d.state === 'paused') ? <Button size="xs" onClick={() => void resumeAll()}>Resume all</Button> : null}
      <Button size="xs" onClick={() => setByUrl(true)}>Download from URL...</Button></Group>}>Downloads</SectionTitle>
    <Table stacked>
      <tbody>
        {dl?.map(d => <tr key={d.id}>
          <td><Code>{d.folder}/{d.filename}</Code></td>
          <td className={s.progress} data-row>{held(d) ? <><DownloadProgress d={d} />
            <Hint>{d.state === 'paused' ? 'Paused at ' : ''}{size(d.done)}{d.total ? ` of ${size(d.total)}` : ''}</Hint></> : d.state === 'done' ? <span className="ok">done</span> : <DownloadEnd d={d} />}</td>
          <td className={s.actions} data-end>{held(d) && <Button size="xs" onClick={() => removeDownload(d)}>{active(d) ? 'Cancel' : 'Remove'}</Button>}</td>
        </tr>)}
        {!dl?.length && <tr><td className="muted">{tq && every?.length ? 'No download matches the search.' : 'None yet'}</td></tr>}
      </tbody>
    </Table>
    <SectionTitle>Find models</SectionTitle>
    <ModelSearch q={q} setQ={setQ} />
    <FromUrl opened={byUrl} onClose={() => setByUrl(false)} />
  </>;
}

function ComfyUI() {
  const { data: build } = useBuild();
  const { data: e } = useEngine(!!build?.running);
  const { data: rel, error } = useReleases(true);
  const [pick, setPick] = useState<string | null>(null), [log, setLog] = useState<boolean | { id: string; label: string }>(false);
  return <>
    <SectionTitle>ComfyUI</SectionTitle>
    <KeyValues rows={[['Release', e?.comfyui ?? '?'], ['Running', e?.running.up ? e.running.version ?? '?' : 'not running']]} />
    <Group mt="md" gap="sm">
      <Dropdown w={220} placeholder="Another release" data={rel ?? []} value={pick} onChange={setPick} aria-label="Release" />
      <Button disabled={!pick || pick === e?.comfyui} onClick={() => pick && setRelease(pick)}>Use it</Button>
    </Group>
    {error && <Notice tone="warn">{String((error as Error).message)}</Notice>}
    <SectionTitle>Engine</SectionTitle>
    <Group gap="sm">
      {e?.running.up ? <><Button onClick={() => engineDo('stop')} disabled={!!build?.running}>Stop</Button>
        <Button onClick={() => engineDo('restart')} disabled={!!build?.running}>Restart</Button></>
        : <Button tone="primary" onClick={() => engineDo('start')} disabled={!!build?.running}>Start</Button>}
      <Button onClick={() => setLog(true)}>Engine log</Button><Button onClick={freeMemory} disabled={!e?.running.up} title="Unload models from the GPU">Free memory</Button>
    </Group>
    <Cards engines={e?.running.cards ?? []} busy={!!build?.running} onLog={setLog} />
    <EngineLog opened={!!log} card={typeof log === 'object' ? log : undefined} onClose={() => setLog(false)} />
  </>;
}

function Import() {
  const { data: build } = useBuild();
  const [folder, setFolder] = useState(''), [c, setC] = useState<Check | null>(null), [checking, setChecking] = useState(false), [err, setErr] = useState('');
  const check = async () => {
    if (!folder.startsWith('/')) return;  // the hint under the field says why
    setChecking(true); setErr(''); setC(null);
    try { setC(await ok(client.GET('/api/manager/import', { params: { query: { folder } } }))); } catch (e) { setErr(String((e as Error).message)); }
    setChecking(false);
  };
  const [started, setStarted] = useState(false);  // this check's import was started
  const importing = build?.running && build.task === 'import', imported = started && !build?.running && build?.ok;
  return <>
    <SectionTitle>Import a ComfyUI install</SectionTitle>
    <Group gap="sm" align="flex-end">
      <TextField label="ComfyUI folder" placeholder="/home/you/ComfyUI" value={folder} onChange={v => { setFolder(v); setC(null); setStarted(false); }} onCommit={() => folder.startsWith('/') && !c && !checking && check()} w={420} maw="100%" />
      <Button loading={checking} disabled={!folder.trim()} onClick={check}>Check</Button>
    </Group>
    {folder.trim() && !folder.startsWith('/') && <Hint mt={4}>Enter the full path, starting with /</Hint>}
    {err && <Notice tone="warn">{err}</Notice>}
    {c && !c.comfyui && <Notice tone="warn">This folder does not contain a ComfyUI install.</Notice>}
    {c?.comfyui && <>
      <ImportRows c={c} />
      {c.done && !started ? <Notice tone="info">This ComfyUI was already imported. Importing again only adds what is new.</Notice> : null}
      <Group mt="md" gap="sm">
        {imported ? <span className="ok">Import finished. Node packs from the install are added when you apply the changes.</span>
          : importing ? <span className={s.state}>Importing: {build.step}...<ProgressBar w={80} value={100} animated /></span>
          : <Button tone={c.done ? 'default' : 'primary'} disabled={!!build?.running} onClick={() => { setStarted(true); bringIn(folder); }}>{c.done ? 'Import again' : 'Import'}</Button>}
      </Group>
    </>}
  </>;
}

/** What an engine has said lately. card: one card's engine, on a machine with several (else the first engine's). */
function EngineLog({ opened, card, onClose }: { opened: boolean; card?: { id: string; label: string }; onClose: () => void }) {
  const { data, error, refetch } = useQuery({ queryKey: ['engine-log', card?.id ?? ''], queryFn: () => ok(client.GET('/api/manager/engine-log', { params: { query: card ? { engine: card.id } : {} } })),
    enabled: opened, staleTime: 0, refetchInterval: opened ? SAFETY() : false });
  useEvent('engine.log', e => { if (opened && e.data.engine === (card?.id ?? 'gpu0')) void refetch(); });  // read when it has new lines
  return <Dialog opened={opened} onClose={onClose} title={card ? `Engine log: ${card.label}` : 'Engine log'} size={1000}>
    <TextBlock maxHeight="65vh" follow>{error ? String((error as Error).message) : data?.text.split('\n').slice(-600).join('\n') ?? ''}</TextBlock>
  </Dialog>;
}

/** A Manager tool's page: its content under the engine's bar (the builder's state, its log, Apply). */
export function EngineView({ children }: { children: React.ReactNode }) {
  const [log, setLog] = useState(false);
  const { data: build } = useBuild();
  const { data: e } = useEngine(!!build?.running);
  const running = !!build?.running;
  useEffect(() => { if (!running) queryClient.invalidateQueries({ queryKey: [K.engine] }); }, [running]);  // a build ended: what runs now
  const n = changes(e?.pending);
  return <TabView tools={<>
    <span style={{ flex: 1 }} />
    {build?.running ? <span className={s.state}>{task(build.task)[0]}: {build.step}...<ProgressBar w={80} value={100} animated /></span>
      : build?.ok === false ? <span className="bad">{build.task === 'import' ? 'The import failed' : 'The last build failed'}</span>
      : build?.ok && build.task === 'import' ? <span className="ok">Import finished</span> : null}
    {(build?.log.length ?? 0) > 0 && <Button onClick={() => setLog(true)}>{build?.task === 'import' ? 'Import log' : 'Build log'}</Button>}
    <Button tone="primary" disabled={!n || !!build?.running} onClick={() => e && apply(<Changes p={e.pending} />)}
      title={n ? 'Rebuilds the engine' : undefined}>{n ? `Apply ${plural(n, 'change')}` : 'Apply'}</Button>
  </>}>
    {children}
    <BuildLog opened={log} onClose={() => setLog(false)} />
  </TabView>;
}

export const PacksView = () => <EngineView><Packs /></EngineView>;
export const DownloadsView = () => <EngineView><Models /></EngineView>;
export const ComfyUIView = () => <EngineView><ComfyUI /></EngineView>;
export const ImportView = () => <EngineView><Import /><ShelfImport /><QueueImport /></EngineView>;
