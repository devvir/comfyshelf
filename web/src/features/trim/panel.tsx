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

/** The frame the player shows, as it moves (stepping, seeking, playing). The player may mount after the panel:
 * looked for until it is there. */
function useFrameShown(id: number, fps: number): number | null {
  const [f, setF] = useState<number | null>(null);
  useEffect(() => {
    let v: HTMLVideoElement | null | undefined, t: ReturnType<typeof setInterval> | undefined;
    const read = () => v && setF(frameAt(v.currentTime, fps));
    const attach = () => {
      v = detailZoom()?.video();
      if (!v) return false;
      for (const e of ['timeupdate', 'seeked', 'loadedmetadata']) v.addEventListener(e, read);
      read();
      return true;
    };
    if (!attach()) t = setInterval(() => { if (attach()) clearInterval(t); }, 250);
    return () => { clearInterval(t); for (const e of ['timeupdate', 'seeked', 'loadedmetadata']) v?.removeEventListener(e, read); };
  }, [id, fps]);
  return f;
}

function Trim({ d }: { d: ImageDetail }) {
  const fps = d.fps!, length = d.frame_count ?? null, video = () => detailZoom()?.video();
  const [start, setStart] = useState(0), [end, setEnd] = useState<number | null>(null), [busy, setBusy] = useState(false);
  useEffect(() => { setStart(0); setEnd(null); }, [d.id]);
  const shown = useFrameShown(d.id, fps);
  const last = end ?? (length ? length - 1 : null), changed = start > 0 || (end != null && (length == null || end < length - 1));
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
  const at = (f: number, title: string) => <button type="button" className={s.at} title={title} onClick={() => go(f)}>{f + 1}</button>;
  return <div className={s.trim} data-viewer>
    <Group gap={4} wrap="nowrap">
      <IconButton icon="prev" label="Previous frame" tip={false} onClick={() => step(-1)} />
      <IconButton icon="next" label="Next frame" tip={false} onClick={() => step(1)} />
      <span className={s.now}>{shown != null ? `Frame ${shown + 1}${length ? ` of ${length}` : ''}` : ''}</span>
      <GhostButton size="compact-sm" onClick={() => { const f = here(); setStart(f); if (last != null && f > last) setEnd(null); }}>Start here</GhostButton>
      <GhostButton size="compact-sm" onClick={() => { const f = here(); setEnd(f); if (f < start) setStart(0); }}>End here</GhostButton>
    </Group>
    <Group gap={6} wrap="nowrap" justify="space-between">
      <span className={s.range}>{(start > 0 || end != null) && last != null
        ? <>Keep {at(start, 'Go to the start')}–{at(last, 'Go to the end')} <span className={s.of}>· {changed
          ? `${last - start + 1} frames · ${clock((last - start + 1) / fps)}` : 'the whole video'}</span></>
        : <span className={s.of}>Pick a start or an end</span>}</span>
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
