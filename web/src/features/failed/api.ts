// Failed jobs, kept by the server until seen to: how many, the ways they failed, a group's jobs; queued again or
// dismissed. What is done shows at once (the group or the job leaves the list), then the server's list is read again.
import { useQuery } from '@tanstack/react-query';
import { create } from 'zustand';
import { client, ok } from '../../api/client';
import { queryClient, refresh } from '../../api/queries';
import { gathered } from '../../lib/events';
import type { components } from '../../api/schema';

export type FailedJobs = components['schemas']['FailedJobs'];
export type FailedGroup = components['schemas']['FailedGroup'];
export type Which = { ids: string[] } | { error: string } | { all: true };

const COUNT = ['failed', 'count'], LIST = ['failed', 'list'];

/** The window: open or not, and the group whose jobs are listed. */
export const useFailed = create<{ open: boolean; group: string | null }>(() => ({ open: false, group: null }));
export const openFailed = () => useFailed.setState({ open: true });

export const useFailedCount = () => useQuery({ queryKey: COUNT, queryFn: () => ok(client.GET('/api/queue/failed/count')), staleTime: Infinity });
export const useFailedList = (group: string | null, limit: number, on: boolean) => useQuery({
  queryKey: [...LIST, group, limit], enabled: on, staleTime: Infinity, placeholderData: p => p,
  queryFn: () => ok(client.GET('/api/queue/failed', { params: { query: { ...(group == null ? {} : { error: group }), limit } } })) });

/** Read again, a few changes at once (a run of jobs failing one after another asks once). */
export const reread = gathered(() => { void queryClient.invalidateQueries({ queryKey: ['failed'] }); }, 400, 3000);

/** The lists without what was just seen to, before the server says so. */
function without(which: Which) {
  const ids = 'ids' in which ? new Set(which.ids) : null;
  const gone = (g: FailedGroup) => 'all' in which || ('error' in which && g.key === which.error);
  let fewer = 0;
  queryClient.setQueriesData<FailedJobs>({ queryKey: LIST }, d => {
    if (!d) return d;
    const jobs = ids ? d.jobs.filter(j => !ids.has(j.id)) : d.groups.some(gone) && 'all' in which ? [] : d.jobs;
    const n = ids ? d.jobs.length - jobs.length : d.groups.filter(gone).reduce((a, g) => a + g.n, 0);
    fewer = Math.max(fewer, n);
    return { ...d, jobs, groups: d.groups.filter(g => !gone(g)), total: Math.max(0, d.total - n) };
  });
  queryClient.setQueryData<{ n: number }>(COUNT, c => c ? { n: Math.max(0, c.n - fewer) } : c);
}

export async function queueAgain(which: Which, front: boolean): Promise<number> {
  without(which);
  try { return (await ok(client.POST('/api/queue/failed/again', { body: { ...which, front } }))).n; }
  finally { reread(); void refresh.queue(); }
}

export async function dismiss(which: Which): Promise<number> {
  without(which);
  try { return (await ok(client.POST('/api/queue/failed/dismiss', { body: { ...which } }))).n; }
  finally { reread(); }
}

/** tasks: only the jobs New task can open. */
export const idsOf = async (which: Which, tasks = false) => (await ok(client.POST('/api/queue/failed/ids', { body: { ...which, tasks } }))).ids;
