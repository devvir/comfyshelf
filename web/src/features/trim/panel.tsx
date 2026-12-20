// The side panel, for a video: Trim. Set where it starts and ends at the frame shown (step frame by frame with the
// buttons, or , and .), then Trim: the part between, a new video in the original's place, the original kept as its
// artifact (app/trimming.py). For ending a video on its best frame before extending it.
import { useEffect, useState } from 'react';
import type { PanelSection } from '../../app/panelSections';
import { client, ok } from '../../api/client';
import { refresh } from '../../api/queries';
import type { ImageDetail } from '../../api/types';
import { session } from '../../store/session';
import { Button, frameAt, GhostButton, Group, IconButton, stepFrame, toast, toastError } from '../../ui';
import { detailZoom } from '../detail/zoomRef';
import s from './Trim.module.css';

const clock = (t: number) => `${Math.floor(t / 60)}:${(t % 60).toFixed(2).padStart(5, '0')}`;

function Trim({ d }: { d: ImageDetail }) {
  const fps = d.fps!, video = () => detailZoom()?.video();
  const [length, setLength] = useState<number | null>(null);  // frames, once the video says how long it is
  const [start, setStart] = useState(0), [end, setEnd] = useState<number | null>(null), [busy, setBusy] = useState(false);
  useEffect(() => { setStart(0); setEnd(null); setLength(null); }, [d.id]);
  useEffect(() => {  // the video's length, when it knows it
    const v = video(), read = () => { if (v && Number.isFinite(v.duration)) setLength(Math.max(1, Math.round(v.duration * fps))); };
    read();
    v?.addEventListener('loadedmetadata', read);
    return () => v?.removeEventListener('loadedmetadata', read);
  }, [d.id, fps]);  // eslint-disable-line react-hooks/exhaustive-deps
  const last = end ?? (length ? length - 1 : null), changed = start > 0 || (end != null && length != null && end < length - 1);
  const here = () => { const v = video(); return v ? frameAt(v.currentTime, fps) : 0; };
  const go = (f: number) => { const v = video(); if (v) { v.pause(); v.currentTime = (f + 0.5) / fps; } };
  const step = (by: number) => { const v = video(); if (v) stepFrame(v, fps, by); };
  const save = async () => {
    if (last == null) return;
    setBusy(true);
    try {
      const r = await ok(client.POST('/api/images/{iid}/trim', { params: { path: { iid: d.id } }, body: { start: (start + 0.5) / fps, end: (last + 0.5) / fps } }));
      refresh.images();
      const ss = session();
      ss.set({ current: r.id, ...(ss.detail?.kind === 'image' && { detail: { kind: 'image', id: r.id } }) });
      toast('The trimmed video took the original\'s place. The original is kept as its artifact.');
    } catch (e) { toastError(e); } finally { setBusy(false); }
  };
  return <div className={s.trim} data-viewer>
    <Group gap={4} wrap="nowrap">
      <IconButton icon="prev" label="Previous frame" tip={false} onClick={() => step(-1)} />
      <IconButton icon="next" label="Next frame" tip={false} onClick={() => step(1)} />
      <GhostButton size="compact-sm" onClick={() => { const f = here(); setStart(f); if (last != null && f > last) setEnd(null); }}>Start here</GhostButton>
      <GhostButton size="compact-sm" onClick={() => { const f = here(); setEnd(f); if (f < start) setStart(0); }}>End here</GhostButton>
    </Group>
    <Group gap={6} wrap="nowrap" justify="space-between">
      <span className={s.range}>
        <button type="button" className={s.at} title="Go to the start" onClick={() => go(start)}>{start + 1}</button>
        {' – '}
        <button type="button" className={s.at} title="Go to the end" onClick={() => last != null && go(last)}>{last != null ? last + 1 : '…'}</button>
        {length != null && <span className={s.of}> of {length} · {clock(((last ?? 0) - start + 1) / fps)}</span>}
      </span>
      <Group gap={4} wrap="nowrap">
        {changed && <GhostButton size="compact-sm" onClick={() => { setStart(0); setEnd(null); }}>Reset</GhostButton>}
        <Button size="compact-sm" tone="primary" disabled={!changed || busy} loading={busy} onClick={save}>Trim</Button>
      </Group>
    </Group>
  </div>;
}

export const sections: PanelSection[] = [
  { id: 'trim', title: 'Trim', order: 16, when: d => !!d.fps && !d.making, View: Trim },
];
