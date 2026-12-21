// The side panel, for a video: its frames on a strip with a handle at each end, as a phone's video editor has. A
// press on the strip takes the video there; dragging a handle shows the frame it is on. The step buttons move the
// handle last taken by one frame, for the exact frame to end on. Trim: the part between the handles, a new video in
// the original's place, the original kept as its artifact (app/trimming.py).
import { useEffect, useState } from 'react';
import type { PanelSection } from '../../app/panelSections';
import { client, ok } from '../../api/client';
import { refresh } from '../../api/queries';
import type { ImageDetail } from '../../api/types';
import { session } from '../../store/session';
import { Button, Check, frameAt, GhostButton, Group, IconButton, RangeStrip, toast, toastError, type RangeEnd } from '../../ui';
import { detailZoom } from '../detail/zoomRef';
import s from './Trim.module.css';

/** Seconds as a phone's editor says them: 4.25 s, or 1:04.25 past a minute. */
const secs = (t: number) => t < 60 ? `${t.toFixed(2)} s` : `${Math.floor(t / 60)}:${(t % 60).toFixed(2).padStart(5, '0')}`;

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
  const fps = d.fps!, count = d.frame_count ?? 0, last = Math.max(0, count - 1);
  const [range, setRange] = useState<[number, number]>([0, last]), [active, setActive] = useState<RangeEnd>('end'), [busy, setBusy] = useState(false);
  const [keep, setKeep] = useState(false);  // the video before stays in the gallery too (the trimmed one's artifact either way)
  useEffect(() => { setRange([0, last]); setActive('end'); }, [d.id, last]);
  const shown = useFrameShown(d.id, fps);
  const go = (f: number) => { const v = detailZoom()?.video(); if (v) { v.pause(); v.currentTime = (f + 0.5) / fps; } };
  const [start, end] = range, changed = start > 0 || end < last;
  const nudge = (by: number) => {
    const [a, b] = range;
    const next: [number, number] = active === 'start' ? [Math.min(b, Math.max(0, a + by)), b] : [a, Math.max(a, Math.min(last, b + by))];
    setRange(next); go(next[active === 'start' ? 0 : 1]);
  };
  const save = async () => {
    setBusy(true);
    try {
      const r = await ok(client.POST('/api/images/{iid}/trim', { params: { path: { iid: d.id } }, body: { start: (start + 0.5) / fps, end: (end + 0.5) / fps,
        keep_original: keep } }));
      refresh.images();
      const ss = session();
      ss.set({ current: r.id, ...(ss.detail?.kind === 'image' && { detail: { kind: 'image', id: r.id } }) });
      toast(keep ? 'The trimmed video is in the gallery beside the original. The original is also kept as its artifact.'
        : 'The trimmed video took the original\'s place. The original is kept as its artifact.');
    } catch (e) { toastError(e); } finally { setBusy(false); }
  };
  const which = active === 'start' ? 'start' : 'end';
  return <div className={s.trim} data-viewer>
    <RangeStrip count={count} value={range} at={shown} active={active} onActive={setActive} label="Keep"
      onChange={(v, moved) => { setRange(v); setActive(moved); go(v[moved === 'start' ? 0 : 1]); }} onSeek={go}>
      {(d.frames ?? []).map(src => <img key={src} src={src} alt="" draggable={false} />)}
    </RangeStrip>
    <Group gap={4} wrap="nowrap">
      <IconButton icon="prev" label={`Move the ${which} back one frame`} tip={false} onClick={() => nudge(-1)} />
      <IconButton icon="next" label={`Move the ${which} forward one frame`} tip={false} onClick={() => nudge(1)} />
      <span className={s.range} title={`${secs(start / fps)} to ${secs((end + 1) / fps)}`}>{secs((end - start + 1) / fps)}{changed && <span className={s.of}> of {secs(count / fps)}</span>}</span>
      {changed && <GhostButton size="compact-sm" onClick={() => { setRange([0, last]); }}>Reset</GhostButton>}
      <Button size="compact-sm" tone="primary" disabled={!changed || busy} loading={busy} onClick={save}>Trim</Button>
    </Group>
    <Check size="xs" label="Keep the original" checked={keep} onChange={setKeep} />
  </div>;
}

export const sections: PanelSection[] = [
  // part of the player: right under it
  { id: 'trim', title: 'Frames', order: 5, when: d => !!d.fps && !!d.frame_count && !d.making, View: Trim },
];
