/** How far a clip's edges can go, and where a drag snaps: plain functions of the project, tested on their own. */
import { num, type Clip, type Project, type Track } from '../model';

/** The frames an edge of a clip can be moved to: its source's limits, and without ripple its neighbours. */
export function edgeRange(track: Track, c: Clip, edge: 'start' | 'end', rate: number, ripple: boolean): { min: number; max: number } {
  const step = num(c.speed) / rate;                // source seconds per timeline frame
  const dur = c.facts.duration ? num(c.facts.duration) : Infinity;
  const first = num(c.source_in);
  const last = first + c.length * step;
  const before = c.reversed ? dur - last : first;  // source left before what the clip's start shows
  const after = c.reversed ? first : dur - last;   // and after what its end shows
  // a held frame (speed 0) shows one moment for as long as it lasts: nothing limits it
  const room = (seconds: number) => (seconds === Infinity || step === 0 ? 1e9 : Math.floor(seconds / step + 1e-9));
  const end = c.start + c.length;
  const others = track.clips.filter((x) => x.id !== c.id);
  if (edge === 'start') {
    const prev = Math.max(0, ...others.filter((x) => x.start < c.start).map((x) => x.start + x.length));
    // with ripple the clip keeps its place and what follows moves, so only its source limits the edge
    const min = ripple ? c.start - room(before) : Math.max(prev, c.start - room(before));
    return { min, max: end - 1 };
  }
  const next = Math.min(...others.filter((x) => x.start >= end).map((x) => x.start), Infinity);
  return { min: c.start + 1, max: Math.min(end + room(after), ripple ? Infinity : next) };
}

/** The frames worth snapping to: every clip edge on every track but those of the clips that move, and the playhead. */
export function snapPoints(p: Project, playhead: number, ...except: string[]): number[] {
  const points = new Set<number>([0, playhead]);
  for (const t of p.tracks) for (const c of t.clips) if (!except.includes(c.id)) { points.add(c.start); points.add(c.start + c.length); }
  return [...points];
}

/** A frame pulled to the nearest point within `reach` frames, or left as it is. */
export function snapTo(frame: number, points: number[], reach: number): number {
  let best = frame;
  let gap = reach + 1;
  for (const p of points) {
    const d = Math.abs(p - frame);
    if (d < gap) { gap = d; best = p; }
  }
  return gap <= reach ? best : frame;
}

/** Where a moved clip lands: its start, or its end, pulled to the nearest point. */
export function snapMove(start: number, length: number, points: number[], reach: number): number {
  const byStart = snapTo(start, points, reach);
  const byEnd = snapTo(start + length, points, reach) - length;
  const pull = (to: number) => (to === start ? Infinity : Math.abs(to - start));  // Infinity: that end did not snap
  if (pull(byStart) === Infinity && pull(byEnd) === Infinity) return start;
  return pull(byStart) <= pull(byEnd) ? byStart : byEnd;
}
