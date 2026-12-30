// Trim: a video cut to the part between two handles, a new video in the original's place, the original kept as its
// artifact (../server.py). In the side panel, for the video shown there; and as a step of the top bar's New task, for
// a video brought there to be worked on (one just uploaded above all: only a part of it may be wanted).
import { useRef, useState } from 'react';
import { Button, panel, player, refresh, toast, toastError, type ImageDetail, type PanelSection, type TaskStep } from 'comfyshelf';
import { cut, Cutter, type Part } from './Cutter';
import s from './Trim.module.css';

function Trim({ d }: { d: ImageDetail }) {
  const [busy, setBusy] = useState(false);
  const save = async (part: Part) => {
    const { keep } = part;
    setBusy(true);
    try {
      const id = await cut(d, part);
      refresh.images();
      panel.show(id);
      toast(keep ? 'The trimmed video is in the gallery beside the original. The original is also kept as its artifact.'
        : 'The trimmed video took the original\'s place. The original is kept as its artifact.');
    } catch (e) { toastError(e); } finally { setBusy(false); }
  };
  return <Cutter d={d} video={player} button={part =>
    <Button size="compact-sm" tone="primary" disabled={!part.changed || busy} loading={busy} onClick={() => void save(part)}>Trim</Button>} />;
}

/** New task's step: the video, and the same strip under it. Trim and continue: the task goes on with the part kept. */
const Step: TaskStep['View'] = ({ it, next, foot }) => {
  const video = useRef<HTMLVideoElement>(null), [busy, setBusy] = useState(false);
  const [part, setPart] = useState<Part | null>(null);
  const go = async () => {
    if (!part) return;
    setBusy(true);
    try { const id = await cut(it, part); refresh.images(); next(id); } catch (e) { toastError(e); setBusy(false); }
  };
  return <>
    <video ref={video} className={s.video} src={it.file} poster={it.thumb} controls muted playsInline preload="metadata" aria-label="The video" />
    <Cutter d={it} video={() => video.current} onPart={setPart} />
    {foot(<Button tone="primary" disabled={!part?.changed || busy} loading={busy} onClick={() => void go()}>Trim and continue</Button>)}
  </>;
};

export const sections: PanelSection[] = [
  // part of the player: right under it
  { id: 'trim', title: 'Frames', order: 5, when: d => !!d.fps && !!d.frame_count && !d.making, View: Trim },
];

export const taskSteps: TaskStep[] = [
  { id: 'trim', title: 'Trim the video', order: 10, when: d => !!d.fps && (d.frame_count ?? 0) > 1 && !d.making, View: Step },
];
