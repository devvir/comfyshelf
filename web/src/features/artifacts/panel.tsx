// The side panel's Artifacts group: the pictures kept on the way to the image (app/artifacts.py), in order. A click
// compares one with the image. An earlier version (a kept original, a video before an extension) can go back to the
// gallery (Restore), a video before an extension can be extended again from there (Extend from here), and a file a
// template was applied to can have it applied again from the original, with other settings (Retry).
import { useQuery } from '@tanstack/react-query';
import type { PanelSection } from '../../app/panelSections';
import { compareWith } from '../../store/session';
import { Clickable, GhostButton, Hint, toastError } from '../../ui';
import type { ImageDetail } from '../../api/types';
import { applicable, openApply } from '../apply/applying';
import { asCard, restoreArtifact, useArtifacts, type Artifact } from './artifacts';
import s from './Artifacts.module.css';

function Actions({ d, a }: { d: ImageDetail; a: Artifact }) {
  const { data: list } = useQuery({ queryKey: ['applying'], queryFn: applicable, staleTime: 600_000, enabled: a.kind === 'extended' || a.kind === 'original' });
  const extend = a.kind === 'extended' ? list?.find(t => t.keeps_source && t.applies_to === 'videos') : undefined;
  const again = a.kind === 'original' && d.applied_from === a.id ? list?.find(t => !t.keeps_source && t.menu === d.applied_with) : undefined;
  if (a.kind !== 'extended' && a.kind !== 'original') return null;
  return <div className={s.actions}>
    {again && <GhostButton size="compact-xs" title={`${again.menu} again from this file, with other settings`}
      onClick={() => openApply({ path: again.path, menu: again.menu, it: d, ids: [d.id], artifact: a.id, retry: true })}>Retry</GhostButton>}
    {extend && <GhostButton size="compact-xs" onClick={() => openApply({ path: extend.path, menu: extend.menu, it: d, ids: [d.id], artifact: a.id })}>Extend from here</GhostButton>}
    <GhostButton size="compact-xs" title="Back to the gallery" onClick={() => void restoreArtifact(a.id).catch(toastError)}>Restore</GhostButton>
  </div>;
}

function Strip({ d }: { d: ImageDetail }) {
  const { data } = useArtifacts(d.id);
  if (!data) return <Hint>Loading…</Hint>;
  return <div className={s.strip}>{data.map(a =>
    <div key={a.id} className={s.item}>
      <Clickable className={s.pick} title="Compare with the image" onClick={() => compareWith(asCard(d, a), d)}>
        <img src={a.thumb} alt={a.label} loading="lazy" />
        <span>{a.label}</span>
      </Clickable>
      <Actions d={d} a={a} />
    </div>)}</div>;
}

export const sections: PanelSection[] = [{
  id: 'artifacts', title: 'Artifacts', order: 45,
  when: d => (d.artifacts ?? 0) > 0,
  aside: d => <Hint>{d.artifacts}</Hint>,
  View: Strip,
}];
