// A video's frames on a strip with a handle at each end, as a phone's video editor has, and what goes with it: the
// step buttons that move the handle last taken by one frame, the length kept, and the button that trims. The side
// panel and New task's step both show this; each says which video element shows the frame a handle is on.
import { useEffect, useState, type ReactNode } from 'react';
import { call, Check, frameAt, GhostButton, Group, IconButton, RangeStrip, type ImageDetail, type RangeEnd } from 'comfyshelf';
import s from './Trim.module.css';

/** Seconds as a phone's editor says them: 4.25 s, or 1:04.25 past a minute. */
const secs = (t: number) => t < 60 ? `${t.toFixed(2)} s` : `${Math.floor(t / 60)}:${(t % 60).toFixed(2).padStart(5, '0')}`;

/** The frame the video shows, as it moves (stepping, seeking, playing). The element may mount after this: looked for
 * until it is there. */
function useFrameShown(id: number, fps: number, video: () => HTMLVideoElement | null): number | null {
  const [f, setF] = useState<number | null>(null);
  useEffect(() => {
    let v: HTMLVideoElement | null | undefined, t: ReturnType<typeof setInterval> | undefined;
    const read = () => v && setF(frameAt(v.currentTime, fps));
    const attach = () => {
      v = video();
      if (!v) return false;
      for (const e of ['timeupdate', 'seeked', 'loadedmetadata']) v.addEventListener(e, read);
      read();
      return true;
    };
    if (!attach()) t = setInterval(() => { if (attach()) clearInterval(t); }, 250);
    return () => { clearInterval(t); for (const e of ['timeupdate', 'seeked', 'loadedmetadata']) v?.removeEventListener(e, read); };
  }, [id, fps]);  // eslint-disable-line react-hooks/exhaustive-deps
  return f;
}

/** The video cut to these frames (the server's part: ../server.py): the new video's id. */
export const cut = async (d: ImageDetail, { range: [start, end], keep }: Part) =>
  (await call<{ id: number }>('POST', `/api/x/trim/videos/${d.id}`, { start: (start + 0.5) / d.fps!, end: (end + 0.5) / d.fps!, keep_original: keep })).id;

/** What is chosen on the strip: the frames kept, whether that is less than the whole video, and whether the original
 *  stays in the gallery. */
export interface Part { range: [number, number]; changed: boolean; keep: boolean }

/** button: the one that trims, on the strip's own line. onPart: told the part whenever it changes, for a button that
 *  is somewhere else. */
export function Cutter({ d, video, button, onPart }: { d: ImageDetail; video: () => HTMLVideoElement | null;
  button?: (part: Part) => ReactNode; onPart?: (part: Part) => void }) {
  const fps = d.fps!, count = d.frame_count ?? 0, last = Math.max(0, count - 1);
  const [range, setRange] = useState<[number, number]>([0, last]), [active, setActive] = useState<RangeEnd>('end');
  const [keep, setKeep] = useState(false);  // the video before stays in the gallery too (the trimmed one's artifact either way)
  useEffect(() => { setRange([0, last]); setActive('end'); }, [d.id, last]);
  const shown = useFrameShown(d.id, fps, video);
  const go = (f: number) => { const v = video(); if (v) { v.pause(); v.currentTime = (f + 0.5) / fps; } };
  const [start, end] = range, changed = start > 0 || end < last;
  const part: Part = { range, changed, keep };
  useEffect(() => { onPart?.({ range: [start, end], changed, keep }); }, [start, end, changed, keep]);  // eslint-disable-line react-hooks/exhaustive-deps
  const nudge = (by: number) => {
    const [a, b] = range;
    const next: [number, number] = active === 'start' ? [Math.min(b, Math.max(0, a + by)), b] : [a, Math.max(a, Math.min(last, b + by))];
    setRange(next); go(next[active === 'start' ? 0 : 1]);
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
      {button?.(part)}
    </Group>
    <Check size="xs" label="Keep the original" checked={keep} onChange={setKeep} />
  </div>;
}
