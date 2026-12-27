// The side panel's Artifacts group: the pictures kept on the way to the image (app/artifacts.py), in order. A click
// compares one with the image, or shows its details when they are not of one kind (the picture a video was made from); its menu (a right click, or its ⋯ button: menu.ts) has the rest: Retry, Extend from
// here, Restore, and Delete.
import type { PanelSection } from '../../app/panelSections';
import { compareWith } from '../../store/session';
import { useRef, useState } from 'react';
import { Clickable, Hint, Icon, IconButton } from '../../ui';
import type { ImageDetail } from '../../api/types';
import { noun } from '../../lib/format';
import { asCard, comparable, showArtifact, useArtifacts, useJobArtifacts, type Artifact } from './artifacts';
import { showArtifactMenu } from './menu';
import s from './Artifacts.module.css';

const Strip = ({ d }: { d: ImageDetail }) => d.making ? <JobArtifacts job={d.making} /> : <Kept d={d} />;
const Kept = ({ d }: { d: ImageDetail }) => <Pictures d={d} data={useArtifacts(d.id).data} />;
/** What a job not done yet, or one that ended without a result, is made from. */
export const JobArtifacts = ({ job }: { job: string }) => <Pictures d={null} data={useJobArtifacts(job).data} />;

/** d: the image they are the artifacts of (null: it is not made yet, and there is nothing to compare them with). */
function Pictures({ d, data }: { d: ImageDetail | null; data?: Artifact[] }) {
  if (!data) return <Hint>Loading…</Hint>;
  if (!data.length) return <Hint>No artifacts left.</Hint>;
  return <div className={s.strip}>{data.map(a => a.sound ? <Heard key={a.id} d={d} a={a} all={data} /> :
    <div key={a.id} className={s.item} data-artifact={a.id}
      onContextMenu={e => { e.preventDefault(); e.stopPropagation(); void showArtifactMenu({ x: e.clientX, y: e.clientY }, d, a, data); }}>
      <Clickable className={s.pick} title={d && comparable(d, a) ? `Compare with the ${noun([d])}` : 'Show details'} onClick={() => d && comparable(d, a) ? compareWith(asCard(d, a), d) : showArtifact(a)}>
        <img src={a.thumb} alt={a.label} loading="lazy" />
      </Clickable>
      <span className={s.foot}><span className={s.label}>{a.label}</span>
        <IconButton icon="more" iconSize={14} size={20} label={`${a.label}: more`} onClick={e => void showArtifactMenu(e.currentTarget, d, a, data)} /></span>
    </div>)}</div>;
}

/** A sound the task was given (a voice, a song): a tile that plays it. */
function Heard({ d, a, all }: { d: ImageDetail | null; a: Artifact; all: Artifact[] }) {
  const audio = useRef<HTMLAudioElement>(null);
  const [playing, setPlaying] = useState(false);
  return <div className={s.item} data-artifact={a.id}
    onContextMenu={e => { e.preventDefault(); e.stopPropagation(); void showArtifactMenu({ x: e.clientX, y: e.clientY }, d, a, all); }}>
    <Clickable className={s.pick} title={playing ? 'Pause' : 'Play'} aria-label={`${a.label}: ${playing ? 'pause' : 'play'}`}
      onClick={() => { const el = audio.current; if (el) void (el.paused ? el.play() : el.pause()); }}>
      <span className={s.sound} data-playing={playing || undefined}><Icon name={playing ? 'pause' : 'play'} size={28} /></span>
    </Clickable>
    <audio ref={audio} src={a.file} preload="none" onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)} onEnded={() => setPlaying(false)} />
    <span className={s.foot}><span className={s.label}>{a.label}</span>
      <IconButton icon="more" iconSize={14} size={20} label={`${a.label}: more`} onClick={e => void showArtifactMenu(e.currentTarget, d, a, all)} /></span>
  </div>;
}

export const sections: PanelSection[] = [{
  id: 'artifacts', title: 'Artifacts', order: 45,
  when: d => (d.artifacts ?? 0) > 0,
  aside: d => <Hint>{d.artifacts}</Hint>,
  View: Strip,
}];
