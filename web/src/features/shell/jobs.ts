// A shelf job (scan, move) ending: refresh what it changed and say what it did. The app's own scans
// speak only when they found something.
import { useEffect, useRef, useState } from 'react';
import type { JobState } from '../../api/types';
import { refresh } from '../../api/queries';
import { toast } from '../../ui';

export const LABEL: Record<string, string> = { scan: 'Scanning', move: 'Moving', 'scan+move': 'Scan + move' };
const DONE: Record<string, string> = { scan: 'Scan', move: 'Move', 'scan+move': 'Scan + move' };

/** What a finished job did, in a few words ('' when nothing changed). */
export function summary(j: JobState): string {
  const name = DONE[j.name || ''] || j.name;
  if (j.error) return `${name} failed: ${j.error}`;
  const r = j.result;
  const scan = !r ? null : 'scan' in r ? r.scan : 'files' in r ? r : null, move = !r ? null : 'move' in r ? r.move : 'planned' in r ? r : null;
  const n = (k: number, word: string) => k ? `${k} ${word}` : '';
  const parts = scan ? [n(scan.new, 'new'), n(scan.moved, 'found moved'), n(scan.missing, 'gone'), n(scan.changed, 'changed'), n(scan.errors, 'unreadable')] : [];
  if (move?.dry_run) parts.push(`${move.planned} to move (see the log)`);
  else if (move) parts.push(n(move.moved, 'sorted'), n(move.failed, 'not moved'));
  const said = parts.filter(Boolean).join(', ');
  return said && `${name}: ${said}`;
}

/** True while the progress should show: while the job runs, and a moment after it ends. */
export function useJobToasts(j: JobState | undefined): boolean {
  const seen = useRef<{ finished: number | null; running: boolean } | null>(null);
  const [lingering, setLingering] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  useEffect(() => {
    if (!j) return;
    const prev = seen.current;
    seen.current = { finished: j.finished, running: j.running };
    if (!prev || j.running) return;  // the first look: what ended before the page opened stays quiet
    if (!prev.running && j.finished === prev.finished) return;  // ended between two looks too (a fast one)
    const said = summary(j);
    if (said || !j.auto) toast(said || `${DONE[j.name || ''] || j.name}: nothing new`);
    refresh.images();
    setLingering(true);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setLingering(false), 1500);
  }, [j]);
  return !!j && (j.running || lingering);
}
