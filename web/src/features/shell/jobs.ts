// A shelf job ending: for one you started, say what it did. The app's own watch (every second) and rescans say
// nothing; what they found appears through the images' events (gallery/listeners.ts).
import { useEffect, useRef, useState } from 'react';
import type { JobState } from '../../api/types';
import { toast } from '../../ui';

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
  const said = found.length ? [`The scan found ${list(found)} images.`] : [];
  if (move?.dry_run) said.push(`${move.planned} files would be moved. The log lists the files.`);
  else if (move) { if (move.moved) said.push(`${move.moved} filed.`); if (move.failed) said.push(`${move.failed} could not be filed.`); }
  return said.join(' ');
}

/** What to say when a job changed nothing. */
export const nothing = (j: JobState) => j.name === 'move' ? 'No image needed filing.' : 'The scan found nothing new.';

/** True while the progress should show: while the job runs, and a moment after it ends. */
export function useJobToasts(j: JobState | undefined): boolean {
  const seen = useRef<{ finished: number | null; running: boolean } | null>(null);
  const [lingering, setLingering] = useState(false);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  useEffect(() => {
    if (!j) return;
    const prev = seen.current;
    seen.current = { finished: j.finished, running: j.running };
    if (!prev || j.running || !j.name) return;  // the first look, and a server just started: what ended before stays quiet
    if (!prev.running && j.finished === prev.finished) return;  // ended between two looks too (a fast one)
    if (!j.auto) toast(summary(j) || nothing(j));  // the gallery reads again on the images' events
    if (j.auto) return;
    setLingering(true);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setLingering(false), 1500);
  }, [j]);
  return !!j && (j.running || lingering);
}
