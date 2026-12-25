// What can be done with an artifact, as one menu: opened by a right click on the artifact, or by its ⋯ button,
// wherever an artifact is shown with its image. Compare it with the image; for an earlier version, Retry (a
// template applied again from the original), Extend from here (a video before an extension), Restore (back to the
// gallery); and delete it, or every artifact of the image, for good.
import { ask, copyPicture, showMenu, toastError, type MenuEntry } from '../../ui';
import type { ImageDetail } from '../../api/types';
import { compareWith } from '../../store/session';
import { noun } from '../../lib/format';
import { applicable, openApply } from '../apply/applying';
import { asCard, deleteArtifacts, restoreArtifact, type Artifact } from './artifacts';

async function entries(d: ImageDetail, a: Artifact, all: Artifact[]): Promise<MenuEntry[]> {
  const earlier = a.kind === 'extended' || a.kind === 'original';
  const list = earlier ? await applicable() : [];
  const extend = a.kind === 'extended' ? list.find(t => t.keeps_source && t.applies_to === 'videos') : undefined;
  const again = a.kind === 'original' && d.applied_from === a.id ? list.find(t => !t.keeps_source && t.menu === d.applied_with) : undefined;
  return [
    { label: 'Compare with the image', run: () => compareWith(asCard(d, a), d) },
    ...(a.video ? [] : [{ label: 'Copy image', run: () => void copyPicture(a.file) }]),
    ...(again ? [{ label: 'Retry', title: `${again.menu} again from this file, with other settings`,
      run: () => openApply({ path: again.path, menu: again.menu, it: d, ids: [d.id], artifact: a.id, retry: true }) }] : []),
    ...(extend ? [{ label: 'Extend from here', run: () => openApply({ path: extend.path, menu: extend.menu, it: d, ids: [d.id], artifact: a.id }) }] : []),
    ...(earlier ? [{ label: 'Restore', title: 'Back to the gallery', run: () => void restoreArtifact(a.id).catch(toastError) }] : []),
    '-',
    { label: 'Delete', danger: true, run: () => void confirmDelete(d, [a]) },
    ...(all.length > 1 ? [{ label: `Delete all ${all.length} artifacts`, danger: true, run: () => void confirmDelete(d, all) }] : []),
  ];
}

async function confirmDelete(d: ImageDetail, gone: Artifact[]) {
  const one = gone.length === 1;
  if (!await ask({ title: one ? `Delete the artifact "${gone[0].label}"?` : `Delete all ${gone.length} artifacts of this ${noun([d])}?`,
    message: one ? `The artifact is deleted for good. The ${noun([d])} and its other artifacts stay.` : `The artifacts are deleted for good. The ${noun([d])} stays.`,
    action: 'Delete', danger: true })) return;
  await deleteArtifacts(d.id, gone.map(x => x.id)).catch(toastError);
}

/** The artifact's menu at a point (a right click), or under the control that opened it. */
export async function showArtifactMenu(at: { x: number; y: number } | Element, d: ImageDetail, a: Artifact, all: Artifact[]) {
  const list = await entries(d, a, all);
  if (at instanceof Element) { const r = at.getBoundingClientRect(); showMenu(r.left, r.bottom + 4, list); } else showMenu(at.x, at.y, list);
}
