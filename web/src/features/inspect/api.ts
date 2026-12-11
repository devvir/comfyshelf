// Inspect's reads and writes: which checkers run here (and each user's defaults), their models' downloads, the jobs.
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import { queryClient } from '../../api/queries';
import type { InspectChecker, InspectInfo } from '../../api/types';

const KEY = 'inspect';

/** What can run here, read while shown; again every two seconds while a model downloads. */
export const useInspect = (on = true) => useQuery({
  queryKey: [KEY], queryFn: () => ok(client.GET('/api/inspect')), enabled: on, staleTime: 0,
  refetchInterval: q => q.state.data?.checkers.some(c => c.models.some(m => m.download?.state === 'downloading') || c.install?.state === 'installing') ? 2000 : false,
});

export const setInspect = (t: InspectInfo) => queryClient.setQueryData([KEY], t);

export async function saveDefaults(body: { rule?: string; checkers?: Record<string, { use?: string; model?: string | null; options?: Record<string, unknown> }> }) {
  setInspect(await ok(client.PUT('/api/inspect/defaults', { body: { rule: body.rule ?? null, checkers: body.checkers ?? {} } })));
}

export async function download(c: InspectChecker, model: string) {
  await ok(client.POST('/api/inspect/download', { body: { checker: c.id, model } }));
  await queryClient.invalidateQueries({ queryKey: [KEY] });
}

/** A checker with a container of its own (HADM) installed and started, or stopped (root). */
export async function install(c: InspectChecker, on: boolean) {
  setInspect(await ok(client.POST('/api/inspect/install', { body: { checker: c.id, on } })));
}

export const gb = (bytes: number) => bytes >= 1e9 ? `${(bytes / 1024 ** 3).toFixed(1)} GB` : `${Math.max(1, Math.round(bytes / 1024 ** 2))} MB`;
