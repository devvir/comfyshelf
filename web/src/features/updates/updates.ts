// What is newer than what runs (app/updates.py), and updating to it. Read when the Update window opens and kept a few
// minutes; read again once the builder has done something or the server came back (it may be the new version).
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import { K } from '../../api/keys';
import { queryClient } from '../../api/queries';
import type { components } from '../../api/schema';
import { onEvent } from '../../lib/events';

export type Updates = components['schemas']['Updates'];
const KEY = ['updates'];

const read = (again: boolean) => ok(client.GET('/api/manager/updates', { params: { query: { again } } }));
export const useUpdates = (enabled: boolean) => useQuery({ queryKey: KEY, queryFn: () => read(false), enabled, staleTime: 600_000, retry: false });
/** Looked for now, not as found in the last minutes. */
export const lookAgain = () => queryClient.fetchQuery({ queryKey: KEY, queryFn: () => read(true), staleTime: 0, retry: false });
onEvent(['build.changed', 'stream.back'], () => void queryClient.invalidateQueries({ queryKey: KEY }));

const begun = () => void queryClient.invalidateQueries({ queryKey: [K.build] });
export async function updateEngine(comfyui: string | null, packs: Record<string, string>) {
  await ok(client.POST('/api/manager/updates/engine', { body: { comfyui, packs } }));
  begun();
}
export async function updateShelf() {
  await ok(client.POST('/api/manager/updates/shelf'));
  begun();
}
