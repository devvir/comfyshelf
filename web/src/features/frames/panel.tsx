// The side panel, for a video: evenly spaced frames side by side, to see what happens in it without playing it
// through. A frame's click takes the video there.
import type { PanelSection } from '../../app/panelSections';
import { detailZoom } from '../detail/zoomRef';
import s from './Frames.module.css';

function seek(i: number, n: number) {
  const v = detailZoom()?.video();
  if (v && Number.isFinite(v.duration)) { v.currentTime = v.duration * (i + 0.5) / n; v.pause(); }
}

function Frames({ d }: { d: { frames?: string[] } }) {
  const fs = d.frames ?? [];
  return <div className={s.strip} data-viewer>{fs.map((src, i) =>  // part of the player: Space after a click plays the video
    <button key={src} type="button" className={s.frame} title={`Frame ${i + 1} of ${fs.length}`} aria-label={`Go to frame ${i + 1} of ${fs.length}`} onClick={() => seek(i, fs.length)}>
      <img src={src} alt="" loading="lazy" draggable={false} /></button>)}</div>;
}

export const sections: PanelSection[] = [
  { id: 'frames', title: 'Frames', order: 15, when: d => (d.frames?.length ?? 0) > 0, View: Frames },
];
