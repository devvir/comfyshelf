// The side panel's Artifacts group: the pictures kept on the way to the image (app/artifacts.py), in order. A click
// compares one with the image.
import type { PanelSection } from '../../app/panelSections';
import { compareWith } from '../../store/session';
import { Clickable, Hint } from '../../ui';
import type { ImageDetail } from '../../api/types';
import { asCard, useArtifacts } from './artifacts';
import s from './Artifacts.module.css';

function Strip({ d }: { d: ImageDetail }) {
  const { data } = useArtifacts(d.id);
  if (!data) return <Hint>Loading…</Hint>;
  return <div className={s.strip}>{data.map(a =>
    <Clickable key={a.id} className={s.item} title="Compare with the image" onClick={() => compareWith(asCard(d, a), d)}>
      <img src={a.thumb} alt={a.label} loading="lazy" />
      <span>{a.label}</span>
    </Clickable>)}</div>;
}

export const sections: PanelSection[] = [{
  id: 'artifacts', title: 'Artifacts', order: 45,
  when: d => (d.artifacts ?? 0) > 0,
  aside: d => <Hint>{d.artifacts}</Hint>,
  View: Strip,
}];
