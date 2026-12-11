// Deleting images for good (the trash's last step): asked first, as it cannot be undone.
import { client, ok } from '../api/client';
import { refresh } from '../api/queries';
import type { Card } from '../api/types';
import { session } from '../store/session';
import { ask, toast, toastError } from '../ui';

/** These images deleted permanently, or everything in the trash (all). */
export async function destroyImages(its: Card[], all = false) {
  const n = all ? 'everything in the trash' : `${its.length} image${its.length > 1 ? 's' : ''}`;
  if (!await ask({ title: `Delete ${n} permanently?`, message: `${all ? 'Everything in the trash' : its.length > 1 ? `The ${its.length} images` : 'The image'} will be deleted permanently. This cannot be undone.`, action: 'Delete permanently', danger: true })) return;
  try {
    const r = await ok(client.POST('/api/images/destroy', { body: all ? { all: true } : { ids: its.map(x => x.id) } }));
    toast(`${r.destroyed} image${r.destroyed === 1 ? '' : 's'} deleted permanently.`);
  } catch (e) { return toastError(e); }
  session().set({ picked: new Set(), detail: null });
  refresh.images();
}
