// What root asks of the model archive: moves (done by the server's worker, one at a time), Always keep, and failed
// moves dismissed. Each returns once asked; the archive's list says when a move is done.
import { client, ok } from '../../api/client';
import { K } from '../../api/keys';
import { queryClient } from '../../api/queries';
import type { components } from '../../api/schema';
import { toastError } from '../../ui';

type State = components['schemas']['ArchiveState'];
const again = () => queryClient.invalidateQueries({ queryKey: [K.archive] });
/** The page shows the change at once; the server's answer (archive.changed) confirms it. */
const shown = (change: (a: State) => State) => queryClient.setQueriesData<State>({ queryKey: [K.archive] }, a => a && change(a));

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

/** A file in a models folder copied into the store, differing from the store's: which copy stays. */
export async function settleFile(name: string, rel: string, keep: 'store' | 'this') {
  shown(a => ({ ...a, misplaced: a.misplaced.map(m => m.name === name ? { ...m, count: m.count - 1, differ: m.differ.filter(r => r !== rel) } : m) }));
  try { await ok(client.POST('/api/archive/settle', { body: { name, rel, keep } })); } catch (e) { toastError(e); }
  await again();
}

/** Damaged stored files deleted. */
export async function deleteStored(rels: string[]) {
  shown(a => ({ ...a, archived: a.archived.filter(m => !rels.includes(m.rel)) }));
  try { await ok(client.POST('/api/archive/delete', { body: { rels } })); } catch (e) { toastError(e); }
  await again();
}

export async function dismissMoves(rels: string[]) {
  try { await ok(client.POST('/api/archive/dismiss', { body: { rels } })); } catch (e) { toastError(e); }
  await again();
}
