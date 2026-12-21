// What root asks of the model archive: moves (done by the server's worker, one at a time), Always keep, and failed
// moves dismissed. Each returns once asked; the archive's list says when a move is done.
import { client, ok } from '../../api/client';
import { K } from '../../api/keys';
import { queryClient } from '../../api/queries';
import { toastError } from '../../ui';

const again = () => queryClient.invalidateQueries({ queryKey: [K.archive] });

export async function moveModels(rels: string[], action: 'archive' | 'restore') {
  try { await ok(client.POST('/api/archive/move', { body: { rels, action } })); } catch (e) { toastError(e); }
  await again();
}

export async function keepModels(names: string[], on: boolean) {
  try { await ok(client.POST('/api/archive/keep', { body: { names, on } })); } catch (e) { toastError(e); }
  await Promise.all([again(), queryClient.invalidateQueries({ queryKey: [K.models] })]);
}

/** A models folder copied whole into the store, moved into place by the server's worker. */
export async function tidyFolder(name: string) {
  try { await ok(client.POST('/api/archive/tidy', { body: { name } })); } catch (e) { toastError(e); }
  await again();
}

/** Damaged stored files deleted. */
export async function deleteStored(rels: string[]) {
  try { await ok(client.POST('/api/archive/delete', { body: { rels } })); } catch (e) { toastError(e); }
  await again();
}

export async function dismissMoves(rels: string[]) {
  try { await ok(client.POST('/api/archive/dismiss', { body: { rels } })); } catch (e) { toastError(e); }
  await again();
}
