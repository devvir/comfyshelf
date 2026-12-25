// The side panel's Artifacts group: the pictures kept on the way to the image (app/artifacts.py), in order. A click
// compares one with the image; its menu (a right click, or its ⋯ button: menu.ts) has the rest: Retry, Extend from
// here, Restore, and Delete.
import type { PanelSection } from '../../app/panelSections';
import { compareWith } from '../../store/session';
import { Clickable, Hint, IconButton } from '../../ui';
import type { ImageDetail } from '../../api/types';
import { asCard, useArtifacts, useJobArtifacts, type Artifact } from './artifacts';
import { openGiven, showArtifactMenu } from './menu';
import s from './Artifacts.module.css';

const Strip = ({ d }: { d: ImageDetail }) => d.making ? <JobArtifacts job={d.making} /> : <Kept d={d} />;
const Kept = ({ d }: { d: ImageDetail }) => <Pictures d={d} data={useArtifacts(d.id).data} />;
/** What a job not done yet, or one that ended without a result, is made from. */
export const JobArtifacts = ({ job }: { job: string }) => <Pictures d={null} data={useJobArtifacts(job).data} />;

/** d: the image they are the artifacts of (null: it is not made yet, and there is nothing to compare them with). */
function Pictures({ d, data }: { d: ImageDetail | null; data?: Artifact[] }) {
  if (!data) return <Hint>Loading…</Hint>;
  if (!data.length) return <Hint>No artifacts left.</Hint>;
  return <div className={s.strip}>{data.map(a =>
    <div key={a.id} className={s.item} data-artifact={a.id}
      onContextMenu={e => { e.preventDefault(); e.stopPropagation(); void showArtifactMenu({ x: e.clientX, y: e.clientY }, d, a, data); }}>
      <Clickable className={s.pick} title={d ? 'Compare with the image' : a.image != null ? 'Show details' : 'Open in a new tab'} onClick={() => d ? compareWith(asCard(d, a), d) : openGiven(a)}>
        <img src={a.thumb} alt={a.label} loading="lazy" />
      </Clickable>
      <span className={s.foot}><span className={s.label}>{a.label}</span>
        <IconButton icon="more" iconSize={14} size={20} label={`${a.label}: more`} onClick={e => void showArtifactMenu(e.currentTarget, d, a, data)} /></span>
    </div>)}</div>;
}

export const sections: PanelSection[] = [{
  id: 'artifacts', title: 'Artifacts', order: 45,
  when: d => (d.artifacts ?? 0) > 0,
  aside: d => <Hint>{d.artifacts}</Hint>,
  View: Strip,
}];
