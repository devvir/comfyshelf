// Deleting images for good (the trash's last step): asked first, as it cannot be undone. A collection nothing uses
// any more (no image, in the trash or queued) is then offered for deleting, so the lists hold only those in use.
import { client, ok } from '../api/client';
import { refresh } from '../api/queries';
import type { Card } from '../api/types';
import { moveOn, nextAfter } from './leave';
import { galleryItems } from '../features/gallery/useGallery';
import { ask, toast, toastError } from '../ui';

/** These images deleted permanently, or everything in the trash (all). */
export async function destroyImages(its: Card[], all = false) {
  const n = all ? 'everything in the trash' : `${its.length} image${its.length > 1 ? 's' : ''}`;
  if (!await ask({ title: `Delete ${n} permanently?`, message: `${all ? 'Everything in the trash' : its.length > 1 ? `The ${its.length} images` : 'The image'} will be deleted permanently. This cannot be undone.`, action: 'Delete permanently', danger: true })) return;
  try {
    const to = nextAfter(all ? galleryItems().filter(x => x.trashed).map(x => x.id) : its.map(x => x.id));
    const r = await ok(client.POST('/api/images/destroy', { body: all ? { all: true } : { ids: its.map(x => x.id) } }));
    toast(`${r.destroyed} image${r.destroyed === 1 ? '' : 's'} deleted permanently.`);
    moveOn(to);
    refresh.images();
    await offerForgetting(r.unused_collections ?? []);
  } catch (e) { return toastError(e); }
}

async function offerForgetting(names: string[]) {
  if (!names.length) return;
  const one = names.length === 1;
  const listed = one ? `The collection ${names[0]}` : `These collections: ${names.join(', ')}.`;
  if (!await ask({ title: one ? `Delete the collection ${names[0]}?` : `Delete ${names.length} collections?`,
    message: one ? `${listed} has no images and no queued jobs any more.` : `${listed} They have no images and no queued jobs any more.`,
    action: one ? 'Delete collection' : 'Delete collections', cancel: 'Keep' })) return;
  const r = await ok(client.POST('/api/labels/collections/forget', { body: { names } }));
  toast(`${r.forgotten.length} collection${r.forgotten.length === 1 ? '' : 's'} deleted.`);
  refresh.images();
}
