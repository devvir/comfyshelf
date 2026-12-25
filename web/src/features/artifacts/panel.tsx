// The side panel's Artifacts group: the pictures kept on the way to the image (app/artifacts.py), in order. A click
// compares one with the image; its menu (a right click, or its ⋯ button: menu.ts) has the rest: Retry, Extend from
// here, Restore, and Delete.
import type { PanelSection } from '../../app/panelSections';
import { compareWith } from '../../store/session';
import { Clickable, Hint, IconButton } from '../../ui';
import type { ImageDetail } from '../../api/types';
import { asCard, useArtifacts } from './artifacts';
import { showArtifactMenu } from './menu';
import s from './Artifacts.module.css';

function Strip({ d }: { d: ImageDetail }) {
  const { data } = useArtifacts(d.id);
  if (!data) return <Hint>Loading…</Hint>;
  if (!data.length) return <Hint>No artifacts left.</Hint>;
  return <div className={s.strip}>{data.map(a =>
    <div key={a.id} className={s.item} data-artifact={a.id}
      onContextMenu={e => { e.preventDefault(); void showArtifactMenu({ x: e.clientX, y: e.clientY }, d, a, data); }}>
      <Clickable className={s.pick} title="Compare with the image" onClick={() => compareWith(asCard(d, a), d)}>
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
