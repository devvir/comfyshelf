// A shelf job ending: for one you started, say what it did. The app's own watch (every second) and rescans say
// nothing; what they found appears through the images' events (gallery/listeners.ts).
import { useEffect, useRef } from 'react';
import { create } from 'zustand';
import type { JobState } from '../../api/types';
import { K } from '../../api/keys';
import { client, ok } from '../../api/client';
import { queryClient } from '../../api/queries';
import { useSession } from '../../store/session';
import { toast, toastError } from '../../ui';

export const LABEL: Record<string, string> = { scan: 'Scanning', move: 'Filing', 'scan+move': 'Rescanning', watch: 'Scanning' };
const DONE: Record<string, string> = { scan: 'scan', move: 'filing', 'scan+move': 'rescan', watch: 'scan' };
const list = (parts: string[]) => parts.length > 1 ? `${parts.slice(0, -1).join(', ')} and ${parts[parts.length - 1]}` : parts[0];

/** What a finished job did, in a sentence or two ('' when nothing changed). */
export function summary(j: JobState): string {
  const name = DONE[j.name || ''] || j.name || 'job';
  if (j.error) return `The ${name} failed. ${j.error}`;
  const r = j.result;
  const scan = !r ? null : 'scan' in r ? r.scan : 'files' in r ? r : null, move = !r ? null : 'move' in r ? r.move : 'planned' in r ? r : null;
  const n = (k: number, word: string) => k ? `${k} ${word}` : '';
  const found = scan ? [n(scan.new, 'new'), n(scan.moved, 'moved'), n(scan.missing, 'missing'), n(scan.changed, 'changed'), n(scan.errors, 'unreadable')].filter(Boolean) : [];
  const said = found.length ? [`The scan found ${list(found)} files.`] : [];
  if (move?.dry_run) said.push(`${move.planned} files would be moved. The log lists the files.`);
  else if (move) { if (move.moved) said.push(`${move.moved} filed.`); if (move.failed) said.push(`${move.failed} could not be filed.`); }
  return said.join(' ');
}

/** What to say when a job changed nothing. */
export const nothing = (j: JobState) => j.name === 'move' ? 'No file needed filing.' : 'The scan found nothing new.';

const linger = create<{ on: boolean }>(() => ({ on: false }));

/** Says how each shelf job you started ended. Called once, by the status bar, which is always there. */
export function useJobToasts(j: JobState | undefined): void {
  const seen = useRef<{ finished: number | null; running: boolean } | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  useEffect(() => {
    if (!j) return;
    const prev = seen.current;
    seen.current = { finished: j.finished, running: j.running };
    if (!prev || j.running || !j.name) return;  // the first look, and a server just started: what ended before stays quiet
    if (!prev.running && j.finished === prev.finished) return;  // ended between two looks too (a fast one)
    if (j.auto) return;  // the gallery reads again on the images' events
    toast(summary(j) || nothing(j));
    linger.setState({ on: true });
    clearTimeout(timer.current);
    timer.current = setTimeout(() => linger.setState({ on: false }), 1500);
  }, [j]);
}

/** True while a job's progress should show: while it runs, and a moment after it ends. The app's own watch (every
 *  few seconds) is never shown. */
export function useJobShown(j: JobState | undefined): boolean {
  const lingering = linger(l => l.on);
  return !!j && !j.auto && (j.running || lingering);
}

/** Starts a shelf job (a scan, a move). dryRun: a move only planned, its plan shown in the library log. */
export async function runJob(name: string, dryRun = false) {
  try {
    await ok(client.POST('/api/jobs/{name}', { params: { path: { name }, query: { dry_run: dryRun } } }));
    if (dryRun) useSession.getState().set({ log: 'library' });
    queryClient.invalidateQueries({ queryKey: [K.jobs] });
  } catch (e) { toastError(e); }
}
