// Inspect's reads and writes: which checkers run here (and each user's defaults), their models' downloads, the jobs.
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import { SAFETY, queryClient } from '../../api/queries';
import { gathered, spaced, useEvent } from '../../lib/events';
import type { InspectChecker, InspectInfo } from '../../api/types';

const KEY = 'inspect';

/** What can run here, read while shown; again when a model download or a checker's install moves on (its download's
 * events, the builder's build.changed), and when the engine answers again. While it does not, read now and then. */
export function useInspect(on = true) {
  useEvent(['download.started', 'download.ended', 'build.changed', 'stream.back'], gatheredRead);  // the engine back: everything is read (manager/listeners.ts)
  useEvent('download.progress', movingRead);  // a model's bar sums its files' downloads: read again while one moves
  return useQuery({
    queryKey: [KEY], queryFn: () => ok(client.GET('/api/inspect')), enabled: on, staleTime: 0,
    refetchInterval: q => !q.state.data?.engine.ok || q.state.data.checkers.some(c => c.models.some(m => m.download?.state === 'downloading') || c.install?.state === 'installing') ? SAFETY() : false,
  });
}
const read = () => void queryClient.invalidateQueries({ queryKey: [KEY] });
const gatheredRead = gathered(read, 300), movingRead = spaced(read, 1500);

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
