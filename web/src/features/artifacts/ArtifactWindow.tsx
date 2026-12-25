// An artifact's details, for one the gallery does not have (one it has shows in the side panel, as any image): the
// file, its hash, and how it was made. From here it can be put in the gallery, to do with it what an image offers.
import { useState } from 'react';
import { errorText } from '../../api/client';
import { bytes } from '../../lib/format';
import { session } from '../../store/session';
import { Button, Dialog, Group, KeyValues, Notice, SectionTitle, Text, toastError } from '../../ui';
import { factsKv, modelKv, samplingKv, videoKv } from '../detail/facts';
import { FileHash, Prompts } from '../detail/prompt';
import { addToGallery, useArtifact, useShownArtifact } from './artifacts';
import s from './Artifacts.module.css';

const close = () => useShownArtifact.setState({ id: null });

export function ArtifactWindow() {
  const id = useShownArtifact(x => x.id), { data: a, error } = useArtifact(id), [busy, setBusy] = useState(false);
  const add = async () => {
    setBusy(true);
    try { const image = await addToGallery(id!); close(); session().set({ detail: { kind: 'image', id: image } }); }
    catch (e) { toastError(e); }
    finally { setBusy(false); }
  };
  return <Dialog opened={id != null} onClose={close} size={760} title={a?.label ?? 'Artifact'}>
    {error ? <Notice>{errorText(error)}</Notice> : !a ? <Text c="dimmed">Loading…</Text> : <div className={s.details}>
      {a.video ? <video className={s.large} src={a.file} controls loop /> : <img className={s.large} src={a.file} alt={a.label} />}
      <div className={s.facts}>
        <KeyValues rows={[['size', [a.width && a.height ? `${a.width}×${a.height}` : null, bytes(a.size)].filter(Boolean).join(', ')], ['sha256', <FileHash key="h" sha={a.sha256} />]]} />
        {a.made ? <>
          <SectionTitle as="h4">Model</SectionTitle><KeyValues rows={modelKv(a.made)} />
          <SectionTitle as="h4">Sampling</SectionTitle><KeyValues rows={samplingKv(a.made)} />
          {videoKv(a.made).length > 0 && <><SectionTitle as="h4">Video</SectionTitle><KeyValues rows={videoKv(a.made)} /></>}
          {factsKv(a.made, 'settings').length > 0 && <><SectionTitle as="h4">Settings</SectionTitle><KeyValues rows={factsKv(a.made, 'settings')} /></>}
          <SectionTitle as="h4">Prompt</SectionTitle><Prompts positive={a.made.positive || '—'} negative={a.made.negative || '—'} />
        </> : <Text size="sm" c="dimmed">The file does not say how it was made.</Text>}
        <Group mt="md" gap="sm">
          <Button tone="primary" loading={busy} onClick={add}>Add to gallery</Button>
          <Button onClick={() => void window.open(a.file, '_blank', 'noopener')}>Open in a new tab</Button>
        </Group>
      </div>
    </div>}
  </Dialog>;
}
