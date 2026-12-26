import { type Clip, colourOf, mediaName, type Project, type Track } from '../model';
import type { EditorHost } from '../host';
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

/** What a clip goes by: its source's name, or for a plain colour the text on it. */
export function clipName(c: Clip, host: EditorHost): string {
  if (!colourOf(c.media)) return host.mediaName?.(c.media) ?? mediaName(c.media);
  const text = String(c.effects.find((x) => x.kind === 'text')?.params.text ?? '').trim();
  return text.split('\n')[0] || 'Colour';
}

/** What makes a clip appear and go: its Fade, or on a title the text's own, which lets the video under it show. */
export function fadeOf(c: Clip) {
  return (colourOf(c.media) && c.effects.find((x) => x.kind === 'text')) || c.effects.find((x) => x.kind === 'fade');
}

/** The tracks as they are listed: the video ones, the one drawn over the others first, then the sound. */
export function asShown(p: Project): Track[] {
  return [...p.tracks.filter((t) => t.kind === 'video').reverse(), ...p.tracks.filter((t) => t.kind === 'audio')];
}

/** The tracks of a kind with nothing on them between two frames, bottom first. */
export function withRoom(p: Project, kind: Track['kind'], from: number, to: number): Track[] {
  return p.tracks.filter((t) => t.kind === kind && !t.clips.some((c) => c.start < to && c.start + c.length > from));
}
