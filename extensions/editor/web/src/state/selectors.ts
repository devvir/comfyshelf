import type { Clip, Project, Track } from '../model';
import type { EditorState } from './store';

export function rateOf(p: Project | null): number {
  if (!p) return 30;
  const [n, d] = p.rate.split('/');
  return Number(n) / Number(d ?? 1);
}

/** The selected clips that are still there, with their tracks. */
export function selectedClips(s: EditorState): { track: Track; clip: Clip }[] {
  const p = s.shown;
  if (!p) return [];
  const want = new Set(s.selection.clips);
  return p.tracks.flatMap((track) => track.clips.filter((c) => want.has(c.id)).map((clip) => ({ track, clip })));
}

/** The clip shown at a frame on a track. */
export function clipOn(t: Track, frame: number): Clip | undefined {
  return t.clips.findLast((c) => c.start <= frame && frame < c.start + c.length);
}

/** The clip a split at the playhead would cut: not one that starts right there. */
export function clipAt(t: Track, frame: number): Clip | undefined {
  const hits = t.clips.filter((c) => c.start < frame && frame < c.start + c.length);
  return hits[hits.length - 1];
}
