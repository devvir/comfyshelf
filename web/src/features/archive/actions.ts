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

export async function dismissMoves(rels: string[]) {
  try { await ok(client.POST('/api/archive/dismiss', { body: { rels } })); } catch (e) { toastError(e); }
  await again();
}
