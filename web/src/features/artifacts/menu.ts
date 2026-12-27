// What can be done with an artifact, as one menu: opened by a right click on the artifact, or by its ⋯ button,
// wherever an artifact is shown with its image. Compare it with the image (of the same kind), see its details, copy its
// hash, put it in the gallery; for an earlier version, Retry (a
// template applied again from the original), Extend from here (a video before an extension), Restore (back to the
// gallery); and delete it, or every artifact of the image, for good.
import { ask, copy, copyPicture, toast, showMenu, toastError, type MenuEntry } from '../../ui';
import type { ImageDetail } from '../../api/types';
import { compareWith, session } from '../../store/session';
import { noun } from '../../lib/format';
import { applicable, extendEntries, openApply } from '../apply/applying';
import { addToGallery, asCard, comparable, deleteArtifacts, restoreArtifact, showArtifact, type Artifact } from './artifacts';

/** What can be done with any artifact, whatever it is the artifact of. */
const always = (a: Artifact, restores = false): MenuEntry[] => a.sound ? [  // a sound: heard, with no details, no copy and no card of its own
  { label: 'Open in a new tab', run: () => void window.open(a.file, '_blank', 'noopener') },
  ...(a.sha256 ? [{ label: 'Copy hash', run: () => copy(a.sha256!, 'Hash') }] : []),
] : [
  { label: 'Show details', run: () => showArtifact(a) },
  { label: 'Open in a new tab', run: () => void window.open(a.file, '_blank', 'noopener') },
  ...(a.sha256 ? [{ label: 'Copy hash', title: 'Search the gallery by it', run: () => copy(a.sha256!, 'Hash') }] : []),
  ...(a.video ? [] : [{ label: 'Copy image', run: () => void copyPicture(a.file) }]),
  ...(a.image == null && !restores ? [{ label: 'Add to gallery', title: 'As an image of its own', run: () => void put(a) }] : []),
];
const put = async (a: Artifact) => {
  try { const id = await addToGallery(a.id); session().set({ detail: { kind: 'image', id } }); toast(`The ${a.video ? 'video' : 'image'} was added to the gallery.`); }
  catch (e) { toastError(e); }
};

async function entries(d: ImageDetail, a: Artifact, all: Artifact[]): Promise<MenuEntry[]> {
  const earlier = a.kind === 'extended' || a.kind === 'original';
  const list = earlier ? await applicable() : [];
  const extend = a.kind === 'extended' ? extendEntries(list, d, [d.id], a.id) : [];
  const again = a.kind === 'original' && d.applied_from === a.id ? list.find(t => !t.keeps_source && t.menu === d.applied_with) : undefined;
  return [
    ...(comparable(d, a) && !a.sound ? [{ label: `Compare with the ${noun([d])}`, run: () => compareWith(asCard(d, a), d) }] : []),
    ...always(a, earlier),
    ...(again ? [{ label: 'Retry', title: `${again.menu} again from this file, with other settings`,
      run: () => openApply({ path: again.path, menu: again.menu, it: d, ids: [d.id], artifact: a.id, retry: true }) }] : []),
    ...(extend.length ? [{ label: 'Extend from here', sub: extend }] : []),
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
export async function showArtifactMenu(at: { x: number; y: number } | Element, d: ImageDetail | null, a: Artifact, all: Artifact[]) {
  const list = a.given || !d ? always(a) : await entries(d, a, all);
  if (at instanceof Element) { const r = at.getBoundingClientRect(); showMenu(r.left, r.bottom + 4, list); } else showMenu(at.x, at.y, list);
}
