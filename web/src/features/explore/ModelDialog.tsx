// A model in the Explorer: its versions, each with its trigger words, its files (where each goes, whether it is
// here already, a download for who may) and pictures: the version's own, and those people made with it, with
// the prompt and settings where they were shared.
import { useEffect, useState } from 'react';
import { Group, Text } from '@mantine/core';
import { errorText } from '../../api/client';
import { Button, Dialog, Dropdown, Hint, Link, Notice, ProgressBar, SectionTitle, Tag, TextBlock, copy, toast } from '../../ui';
import { count, download, fillFrom, size, useExamples, useModel, type Card, type Download, type ModelFile, type Picture } from './api';
import { active } from './Downloads';
import { session } from '../../store/session';
import s from './Explore.module.css';

function FileRow({ f, canDownload, downloads }: { f: ModelFile; canDownload: boolean; downloads: Download[] }) {
  const [folder, setFolder] = useState(f.folder);
  const d = downloads.find(x => x.filename === f.name && x.url === f.url);
  const here = f.installed ?? (d?.state === 'done' ? d.folder : null);
  return <div className={s.file}>
    <span className={s.fileName} title={f.name}>{f.name}</span>
    <Text size="xs" c="dimmed">{[size(f.size), f.format].filter(Boolean).join(' · ')}</Text>
    <span className={s.gap} />
    {here ? <Tag tone="info" title={`In ${here}`}>Installed</Tag>
      : d && active(d) ? <span className={s.fileBar}><ProgressBar value={d.total ? d.done / d.total * 100 : 0} animated={!d.total} /></span>
        : canDownload ? <>
          <Dropdown size="xs" w={150} aria-label={`Folder for ${f.name}`} value={folder} onChange={v => v && setFolder(v)}
            data={[...new Set([f.folder, 'checkpoints', 'diffusion_models', 'loras', 'vae', 'text_encoders', 'controlnet', 'embeddings', 'upscale_models'])]} />
          <Button size="compact-sm" tone="primary" onClick={() => download(f, folder).then(() => toast(`Downloading ${f.name}`), e => toast(errorText(e)))}>Download</Button>
        </> : null}
    {d?.state === 'failed' && <Hint tone="error">{d.error || 'Failed'}</Hint>}
  </div>;
}

function Pictures({ list, onPick, picked }: { list: Picture[]; onPick: (p: Picture) => void; picked: Picture | null }) {
  return <div className={s.pics}>{list.map(p => <button key={p.url} type="button" className={s.shot} data-on={picked?.url === p.url || undefined} data-meta={!!p.meta || undefined}
    title={p.meta ? 'How it was made' : undefined} onClick={() => onPick(p)}>
    <img src={p.thumb || p.url} alt="" loading="lazy" referrerPolicy="no-referrer" onError={e => { e.currentTarget.parentElement!.hidden = true; }} />
  </button>)}</div>;
}

export function ModelDialog({ card, site, canDownload, downloads, examples, onClose }: { card: Card; site: string; canDownload: boolean; downloads: Download[]; examples: boolean; onClose: () => void }) {
  const { data: m, error } = useModel(card.source, card.id);
  const [vid, setVid] = useState<string | null>(null);
  const [shot, setShot] = useState<Picture | null>(null);
  useEffect(() => { setVid(null); setShot(null); }, [card.id]);
  const v = m?.versions.find(x => x.id === vid) ?? m?.versions[0];
  const made = useExamples(card.source, v?.id ?? null, examples);
  const meta = shot?.meta;
  const settings = meta ? [meta.sampler, meta.steps != null && `${meta.steps} steps`, meta.cfg != null && `CFG ${meta.cfg}`, meta.seed != null && `seed ${meta.seed}`, meta.size].filter(Boolean).join(' · ') : '';
  return <Dialog opened onClose={onClose} size={980} title={card.name}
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
        <Group gap={6} wrap="wrap">{v.words.map(w => <button key={w} type="button" className={s.word} title="Copy" onClick={() => copy(w, 'Trigger word')}>{w}</button>)}</Group>
      </>}

      <SectionTitle>Files</SectionTitle>
      {v.files.length ? <div className={s.files}>{v.files.map(f => <FileRow key={f.url} f={f} canDownload={canDownload} downloads={downloads} />)}</div>
        : <Text size="sm" c="dimmed">No model files in this version.</Text>}

      {v.pictures.length > 0 && <><SectionTitle>Pictures</SectionTitle><Pictures list={v.pictures} onPick={setShot} picked={shot} /></>}
      {examples && (made.data?.length ?? 0) > 0 && <><SectionTitle>Made with it</SectionTitle><Pictures list={made.data!} onPick={setShot} picked={shot} /></>}

      {shot && <div className={s.shown} key={shot.url} ref={el => el?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })}>
        <img src={shot.url} alt="" referrerPolicy="no-referrer" />
        <div className={s.how}>
          {meta ? <>
            <Text size="xs" c="dimmed">Prompt</Text><TextBlock maxHeight={160}>{meta.prompt}</TextBlock>
            {meta.negative && <><Text size="xs" c="dimmed">Negative</Text><TextBlock maxHeight={90}>{meta.negative}</TextBlock></>}
            {settings && <Text size="sm">{settings}</Text>}
            <Group gap="sm"><Button size="compact-sm" tone="primary" onClick={() => { session().set({ gen: { fill: fillFrom(meta) } }); onClose(); }}>New task...</Button>
              <Button size="compact-sm" onClick={() => copy(meta.prompt || '', 'Prompt')}>Copy prompt</Button>
              {meta.negative && <Button size="compact-sm" onClick={() => copy(meta.negative || '', 'Negative')}>Copy negative</Button>}</Group>
          </> : <Text size="sm" c="dimmed">Its maker did not share how it was made.</Text>}
        </div>
      </div>}

      {m.description && <><SectionTitle>About</SectionTitle><Text size="sm" className={s.about}>{m.description}</Text></>}
    </div>}
  </Dialog>;
}
