// A shelf job ending: refresh what it changed and, for one you started, say what it did. The app's own watch
// (every few seconds) and rescans say nothing; what they found just appears.
import { useEffect, useRef, useState } from 'react';
import type { JobState } from '../../api/types';
import { refresh } from '../../api/queries';
import { toast } from '../../ui';

export const LABEL: Record<string, string> = { scan: 'Scanning', move: 'Filing', 'scan+move': 'Rescanning', watch: 'Scanning' };
const DONE: Record<string, string> = { scan: 'Scan', move: 'Filing', 'scan+move': 'Rescan', watch: 'Scan' };

/** What a finished job did, in a few words ('' when nothing changed). */
export function summary(j: JobState): string {
  const name = DONE[j.name || ''] || j.name;
  if (j.error) return `${name} failed: ${j.error}`;
  const r = j.result;
  const scan = !r ? null : 'scan' in r ? r.scan : 'files' in r ? r : null, move = !r ? null : 'move' in r ? r.move : 'planned' in r ? r : null;
  const n = (k: number, word: string) => k ? `${k} ${word}` : '';
  const parts = scan ? [n(scan.new, 'new'), n(scan.moved, 'found moved'), n(scan.missing, 'gone'), n(scan.changed, 'changed'), n(scan.errors, 'unreadable')] : [];
  if (move?.dry_run) parts.push(`${move.planned} to move (see the log)`);
  else if (move) parts.push(n(move.moved, 'filed'), n(move.failed, 'not filed'));
  const said = parts.filter(Boolean).join(', ');
  return said && `${name}: ${said}`;
}

/** True while the progress should show: while the job runs, and a moment after it ends. */
export function useJobToasts(j: JobState | undefined): boolean {
  const seen = useRef<{ finished: number | null; running: boolean; changes: number } | null>(null);
  const [lingering, setLingering] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  useEffect(() => {
    if (!j) return;
    const prev = seen.current;
    seen.current = { finished: j.finished, running: j.running, changes: j.changes ?? 0 };
    // the library changed since the last look (by any job: one that ran after it says nothing of the change)
    if (prev && (j.changes ?? 0) !== prev.changes) refresh.images();
    if (!prev || j.running || !j.name) return;  // the first look, and a server just started: what ended before stays quiet
    if (!prev.running && j.finished === prev.finished) return;  // ended between two looks too (a fast one)
    if (!j.auto) { toast(summary(j) || `${DONE[j.name || ''] || j.name}: nothing new`); refresh.images(); }
    if (j.auto) return;
    setLingering(true);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setLingering(false), 1500);
  }, [j]);
  return !!j && (j.running || lingering);
}
