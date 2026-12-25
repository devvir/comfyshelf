// What the Manager's controls do: packs added, removed, updated; ComfyUI's release; Apply (the engine rebuilt);
// model downloads. Each refreshes what shows it.
import { K } from '../../api/keys';
import { client, ok } from '../../api/client';
import { queryClient } from '../../api/queries';
import { ask, askText, toast, toastError } from '../../ui';

const refresh = () => {
  for (const k of [K.engine, K.packCatalog, K.build]) queryClient.invalidateQueries({ queryKey: [k] });
};

async function tryIt(fn: () => Promise<unknown>, done?: string) {
  try { await fn(); if (done) toast(done); } catch (e) { toastError(e); }
  refresh();
}

const short = (url: string) => url.replace(/^https?:\/\/(www\.)?github\.com\//, '');

export const addPack = (url: string, note?: string) =>
  tryIt(() => ok(client.POST('/api/manager/packs', { body: { url, note: note ?? null } })), `${short(url)} added. Apply the changes to install ${short(url)}.`);

export async function addPackByUrl() {
  const url = await askText({ title: 'Add a node pack', action: 'Add', input: { label: 'Git URL', value: 'https://github.com/' } });
  if (url && url !== 'https://github.com/') await addPack(url);
}

export async function removePack(url: string) {
  if (await ask({ title: `Remove ${short(url)}?`, message: `The nodes of ${short(url)} will be removed from the engine when you apply the changes.`, action: 'Remove', danger: true }))
    await tryIt(() => ok(client.DELETE('/api/manager/packs', { params: { query: { url } } })));
}

export const updatePack = (url: string) =>
  tryIt(() => ok(client.POST('/api/manager/packs/update', { body: { url } })), `${short(url)} set to its latest version. Apply the changes to update ${short(url)}.`);

export const setRelease = (version: string) =>
  tryIt(() => ok(client.PUT('/api/manager/comfyui', { body: { version } })), `ComfyUI ${version} selected. Apply the changes to switch.`);

/** The engine rebuilt with the changes (listed in the question) and restarted. */
export async function apply(list?: React.ReactNode) {
  if (!await ask({ title: 'Apply the changes?', message: <>{list}The engine will be rebuilt and restarted. Any running job will be cancelled.</>, action: 'Apply' })) return;
  await tryIt(() => ok(client.POST('/api/manager/apply')));
}

export const importFrom = (folder: string) => ok(client.POST('/api/manager/import', { body: { folder } }));
export async function bringIn(folder: string) {
  await tryIt(() => importFrom(folder), 'Importing ComfyUI');
}

/** Packs added to the engine (those it lacks) and the engine rebuilt with them: what installing them takes. */
export async function installPacks(urls: string[]) {
  const have = new Set((await ok(client.GET('/api/manager/engine'))).packs.map(p => p.url.toLowerCase()));
  for (const url of urls) if (!have.has(url.toLowerCase())) await ok(client.POST('/api/manager/packs', { body: { url, note: null } }));
  await ok(client.POST('/api/manager/apply'));
  refresh();
}

export async function download(url: string, folder: string, filename?: string) {
  try {
    await ok(client.POST('/api/manager/downloads', { body: { url, folder, filename: filename || null } }));
    toast(`Downloading ${filename || url.split('/').pop()?.split('?')[0]}`);
  } catch (e) { toastError(e); }
  queryClient.invalidateQueries({ queryKey: [K.downloads] });
}

export async function engineDo(action: 'start' | 'stop' | 'restart') {
  if (action !== 'start' && !await ask({ title: action === 'stop' ? 'Stop the engine?' : 'Restart the engine?', message: 'Any running job will be cancelled.', action: action === 'stop' ? 'Stop' : 'Restart', danger: action === 'stop' }))
    return;
  await tryIt(() => ok(client.POST('/api/manager/engine/{action}', { params: { path: { action } } })));
}

/** One card's engine started or stopped (a machine with several cards). busy: the card runs a job now. */
export async function cardDo(action: 'start' | 'stop', card: { id: string; label: string }, busy = false) {
  if (action === 'stop' && busy && !await ask({ title: `Stop ${card.label}?`, message: `The job running on ${card.label} goes back to the front of the queue.`, action: 'Stop', danger: true }))
    return;
  await tryIt(() => ok(client.POST('/api/manager/engine/{action}', { params: { path: { action }, query: { engine: card.id } } })));
  void queryClient.invalidateQueries({ queryKey: ['engines'] });
}

/** Which cards have an engine. ComfyShelf restarts with them. */
export async function changeCards(cards: number[], labels: string[]) {
  if (!await ask({ title: 'Change the cards in use?', message: `ComfyShelf restarts with ${labels.join(' and ')}. Every running job stops and goes back to the queue.`, action: 'Change' }))
    return false;
  await tryIt(() => ok(client.PUT('/api/manager/cards', { body: { cards } })));
  void queryClient.invalidateQueries({ queryKey: ['machine-cards'] });
  return true;
}

export async function freeMemory() {
  try { await ok(client.POST('/api/manager/free')); toast('Models unloaded from the GPU'); } catch (e) { toastError(e); }
}

export { short };
