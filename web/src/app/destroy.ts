// Deleting images for good (from the trash, or at once): asked first, as it cannot be undone. A collection nothing uses
// any more (no image, in the trash or queued) is then offered for deleting, so the lists hold only those in use.
import { cardsGone } from '../api/cards';
import { client, ok } from '../api/client';
import { hopeful } from '../api/hopeful';
import { refresh } from '../api/queries';
import type { Card } from '../api/types';
import { moveOn, nextAfter } from './leave';
import { galleryItems } from '../features/gallery/useGallery';
import { session } from '../store/session';
import { ask, toast, toastError } from '../ui';
import { noun, plural, things } from '../lib/format';

/** These images deleted (not kept in the trash, wherever they are now), or everything in the trash (all). */
export async function destroyImages(its: Card[], all = false) {
  const n = all ? 'everything in the trash' : things(its);
  if (!all && !its.length) return;
  if (!await ask({ title: `Delete ${n}?`, message: `${all ? 'Everything in the trash' : its.length > 1 ? `The ${n}` : `The ${noun(its)}`} will be deleted. This cannot be undone.`, action: 'Delete', danger: true })) return;
  // shown at once, then made (api/hopeful.ts): refused, the images are back and the reason is said
  const gone = all ? galleryItems().filter(x => x.trashed) : its, ids = gone.map(x => x.id);
  const was = { picked: session().picked, current: session().current, detail: session().detail };
  moveOn(nextAfter(ids));
  try {
    // the server checks each file not yet in the trash is still the version shown here
    const r = await hopeful(cardsGone(ids), async () => all
      ? { ...await ok(client.POST('/api/images/destroy', { body: { all: true } })), changed: 0, read_only: 0 }
      : ok(client.POST('/api/images/delete', { body: { items: its.map(x => ({ id: x.id, v: x.v })), for_good: true } })));
    toast(`${all && !gone.length ? plural(r.destroyed ?? 0, 'file') : things(gone, r.destroyed ?? 0)} deleted.${r.changed ? ` ${r.changed} kept because the file changed.` : ''}${r.read_only ? ` ${r.read_only} kept because the file is read-only.` : ''}`);
    refresh.images();
    await offerForgetting(r.unused_collections ?? []);
  } catch (e) { session().set(was); refresh.images(); return toastError(e); }
}

async function offerForgetting(names: string[]) {
  if (!names.length) return;
  const one = names.length === 1;
  const listed = one ? `The collection ${names[0]}` : `These collections: ${names.join(', ')}.`;
  if (!await ask({ title: one ? `Delete the collection ${names[0]}?` : `Delete ${names.length} collections?`,
    message: one ? `${listed} has no images, videos or queued jobs any more.` : `${listed} They have no images, videos or queued jobs any more.`,
    action: one ? 'Delete collection' : 'Delete collections', cancel: 'Keep' })) return;
  const r = await ok(client.POST('/api/labels/collections/forget', { body: { names } }));
  toast(`${r.forgotten.length} collection${r.forgotten.length === 1 ? '' : 's'} deleted.`);
  refresh.images();
}
