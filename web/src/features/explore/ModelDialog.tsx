// A model in the Explorer: its versions, each with its trigger words, its files (where each goes, whether it is
// here already, a download for who may) and pictures: those its author shows, and those others made with it.
// A picture opens large over the window (Lightbox), with how it was made where that was shared: a new task
// from it, or its workflow on the canvas (the whole one where the site or the file kept it, else a plain one
// made from the prompt and settings).
import { Costs } from '../models/Costs';
import { DownloadEnd } from '../downloads/DownloadEnd';
import { useEffect, useState } from 'react';
import { Group, Loader, Text } from '../../ui';
import { errorText } from '../../api/client';
import { Button, CopyWords, Dialog, Dropdown, Lightbox, Link, Notice, SectionTitle, Tag, TextBlock, copy, toast } from '../../ui';
import { count, download, fillFrom, openInCanvas, size, useExamples, useModel, usePicture, type Card, type Download, type ModelFile, type Picture, type Version } from './api';
import { DownloadProgress, held } from '../downloads/pausing';
import { session } from '../../store/session';
import s from './Explore.module.css';

function FileRow({ f, canDownload, downloads }: { f: ModelFile; canDownload: boolean; downloads: Download[] }) {
  const [folder, setFolder] = useState(f.folder);
  const d = downloads.find(x => x.filename === f.name && x.url === f.url);
  const here = f.installed ?? (d?.state === 'done' ? d.folder : null);
  return <div className={s.file}>
    <span className={s.fileName} title={f.name}>{f.name}</span>
    <Text size="xs" c="dimmed">{[size(f.size), f.format].filter(Boolean).join(' · ')}</Text>
    <Costs cost={f.cost} heavy={f.heavy} />
    <span className={s.gap} />
    {here ? <Tag tone="info" title={`In ${here}`}>Installed</Tag>
      : d && held(d) ? <span className={s.fileBar}><DownloadProgress d={d} /></span>
        : canDownload ? <>
          <Dropdown size="xs" w={150} aria-label={`Folder for ${f.name}`} value={folder} onChange={v => v && setFolder(v)}
            data={[...new Set([f.folder, 'checkpoints', 'diffusion_models', 'loras', 'vae', 'text_encoders', 'controlnet', 'embeddings', 'upscale_models'])]} />
          <Button size="compact-sm" tone="primary" onClick={() => download(f, folder).then(() => toast(`Downloading ${f.name}`), e => toast(errorText(e)))}>Download</Button>
        </> : null}
    {d && (d.state === 'failed' || d.state === 'cancelled') && <div className={s.fileEnd}><DownloadEnd d={d} /></div>}
  </div>;
}

function Pictures({ list, from, onOpen }: { list: Picture[]; from: number; onOpen: (i: number) => void }) {
  return <div className={s.pics}>{list.map((p, i) => <button key={p.url} type="button" className={s.shot} data-meta={!!p.meta || p.more || undefined}
    title={p.meta || p.more ? 'How it was generated' : undefined} onClick={() => onOpen(from + i)}>
    <img src={p.thumb || p.url} alt="" loading="lazy" referrerPolicy="no-referrer" onError={e => { e.currentTarget.parentElement!.hidden = true; }} />
  </button>)}</div>;
}

/** How a picture was generated, beside it: the prompts, the settings, and what to do with them. A list of pictures
 * often comes without that: the site is then asked about this picture when it is opened. */
function HowMade({ p: listed, source, nsfw, version, onDone }: { p: Picture; source: string; nsfw: boolean; version: Version; onDone: () => void }) {
  const asked = usePicture(source, listed, nsfw);
  const p = asked.data?.meta ? { ...listed, meta: asked.data.meta } : listed, meta = p.meta;
  const settings = meta ? [meta.model, [meta.sampler, meta.scheduler].filter(Boolean).join(' '), meta.steps != null && `${meta.steps} steps`, meta.cfg != null && `CFG ${meta.cfg}`,
    meta.seed != null && `seed ${meta.seed}`, meta.size, meta.clip_skip != null && `clip skip ${meta.clip_skip}`, meta.hires && `hires ${meta.hires}`].filter(Boolean).join(' · ') : '';
  const [busy, setBusy] = useState(false);
  const canvas = async () => { setBusy(true); try { if (await openInCanvas(p, version)) onDone(); } finally { setBusy(false); } };
  if (asked.isLoading) return <Group gap="sm"><Loader size="xs" /><Text size="sm" c="dimmed">Asking the site how this picture was generated...</Text></Group>;
  return <>
    {meta?.prompt ? <>
      <Text size="xs" c="dimmed">Prompt</Text><TextBlock maxHeight={220}>{meta.prompt}</TextBlock>
      {meta.negative && <><Text size="xs" c="dimmed">Negative</Text><TextBlock maxHeight={120}>{meta.negative}</TextBlock></>}
      {settings && <Text size="sm">{settings}</Text>}
    </> : <Text size="sm" c="dimmed">{meta?.workflow ? 'This picture has a workflow but no readable prompt.' : 'The site has no details on how this picture was generated.'}</Text>}
    <Group gap="sm">
      {meta?.prompt && <Button size="compact-sm" tone="primary" onClick={() => { session().set({ gen: { fill: fillFrom(meta) } }); onDone(); }}>New task...</Button>}
      <Button size="compact-sm" loading={busy} onClick={canvas}>Open in canvas</Button>
      {meta?.prompt && <Button size="compact-sm" onClick={() => copy(meta.prompt || '', 'Prompt')}>Copy prompt</Button>}
      {meta?.negative && <Button size="compact-sm" onClick={() => copy(meta.negative || '', 'Negative')}>Copy negative</Button>}
    </Group>
  </>;
}

export function ModelDialog({ card, nsfw, site, canDownload, downloads, examples, base, onClose }: { card: Card; nsfw: boolean; site: string; canDownload: boolean; downloads: Download[]; examples: boolean; base?: string; onClose: () => void }) {
  const { data: m, error } = useModel(card.source, card.id, nsfw);
  const [vid, setVid] = useState<string | null>(null);
  const [shot, setShot] = useState<number | null>(null);  // the picture open large: its place in all of them
  useEffect(() => { setVid(null); setShot(null); }, [card.id]);
  // the version picked; at first, one for the base model the list is filtered by (the newest one, else the newest of all)
  const v = m?.versions.find(x => x.id === vid) ?? (base ? m?.versions.find(x => x.base.toLowerCase() === base.toLowerCase()) : undefined) ?? m?.versions[0];
  const made = useExamples(card.source, v?.id ?? null, examples, nsfw);
  const mine = v?.pictures ?? [], theirs = examples ? made.data ?? [] : [], all = [...mine, ...theirs];
  const open = shot != null ? all[shot] : null;
  return <Dialog opened onClose={onClose} size={980} title={card.name} closeOnEscape={shot == null}  /* Esc closes the picture over it first */
    subtitle={[card.type, card.creator && `by ${card.creator}`, card.downloads ? `↓ ${count(card.downloads)}` : ''].filter(Boolean).join(' · ')}>
    {error ? <Notice>{errorText(error)}</Notice> : !m || !v ? <Text c="dimmed">Loading…</Text> : <div className={s.model}>
      <Group gap="sm" wrap="wrap">
        {m.versions.length > 1 && <Dropdown size="xs" w={220} aria-label="Version" value={v.id} onChange={x => { if (x) { setVid(x); setShot(null); } }}
          data={m.versions.map(x => ({ value: x.id, label: [x.name, x.base].filter(Boolean).join(' · ') }))} />}
        {v.base && <Tag>{v.base}</Tag>}
        {m.gated && <Tag tone="warn" title="Token in Settings">Needs an account</Tag>}
        <span className={s.gap} />
        <Link href={m.page} size="sm">Open at {site}</Link>
      </Group>

      {v.words.length > 0 && <>
        <SectionTitle>Trigger words</SectionTitle>
        <CopyWords words={v.words} what="Trigger word" />
      </>}

      <SectionTitle>Files</SectionTitle>
      {v.files.length ? <div className={s.files}>{v.files.map(f => <FileRow key={f.url} f={f} canDownload={canDownload} downloads={downloads} />)}</div>
        : <Text size="sm" c="dimmed">No model files in this version.</Text>}

      {mine.length > 0 && <><SectionTitle>By the author</SectionTitle><Pictures list={mine} from={0} onOpen={setShot} /></>}
      {theirs.length > 0 && <><SectionTitle>By the community</SectionTitle><Pictures list={theirs} from={mine.length} onOpen={setShot} /></>}

      {open && <Lightbox title={shot! < mine.length ? 'By the author' : 'By the community'} count={all.length} index={shot!} onIndex={setShot}
        onClose={() => setShot(null)} src={open.url} thumb={open.thumb} side={<HowMade key={open.url} p={open} source={card.source} nsfw={nsfw} version={v} onDone={onClose} />} />}

      {m.description && <><SectionTitle>About</SectionTitle><Text size="sm" className={s.about}>{m.description}</Text></>}
    </div>}
  </Dialog>;
}
