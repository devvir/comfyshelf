/**
 * What an edit will look like, worked out in the page so the timeline answers at once. Only where a clip goes is
 * predicted, for the edits made by dragging and cutting; the server's answer replaces the prediction (and refuses
 * what the rules forbid). An edit with no prediction here shows when the server answers.
 */
import type { EditData } from '../api/client';
import type { Clip, Project, Track } from '../model';

type Change = (p: Project) => Project;

function onTrack(p: Project, trackId: string, f: (t: Track) => Track): Project {
  return { ...p, tracks: p.tracks.map((t) => (t.id === trackId ? f(t) : t)) };
}

function trackOf(p: Project, clipId: string): Track | undefined {
  return p.tracks.find((t) => t.clips.some((c) => c.id === clipId));
}

function sorted(clips: Clip[]): Clip[] {
  return [...clips].sort((a, b) => a.start - b.start);
}

const PREDICT: Record<string, (e: EditData) => Change | null> = {
  move: (e) => (p) => {
    const from = trackOf(p, e.clip as string);
    const clip = from?.clips.find((c) => c.id === e.clip);
    if (!from || !clip) return p;
    const to = (e.track as string | undefined) ?? from.id;
    const moved = { ...clip, start: e.start as number };
    const without = onTrack(p, from.id, (t) => ({ ...t, clips: t.clips.filter((c) => c.id !== clip.id),
      transitions: t.transitions.filter((x) => x.left !== clip.id && x.right !== clip.id) }));
    return onTrack(without, to, (t) => ({ ...t, clips: sorted([...t.clips, moved]) }));
  },
  trim: (e) => (p) => {
    const t = trackOf(p, e.clip as string);
    const c = t?.clips.find((x) => x.id === e.clip);
    if (!t || !c) return p;
    const to = e.to as number;
    const changed = e.edge === 'end' ? { ...c, length: to - c.start } : e.ripple ? { ...c, length: c.length - (to - c.start) } : { ...c, start: to, length: c.length - (to - c.start) };
    const shift = e.ripple ? changed.start + changed.length - (c.start + c.length) : 0;
    return onTrack(p, t.id, (tr) => ({ ...tr, clips: tr.clips.map((x) => (x.id === c.id ? changed : x.start >= c.start + c.length ? { ...x, start: x.start + shift } : x)) }));
  },
  split: (e) => (p) => {
    const t = trackOf(p, e.clip as string);
    const c = t?.clips.find((x) => x.id === e.clip);
    const at = e.at as number;
    if (!t || !c || at <= c.start || at >= c.start + c.length) return p;
    const right = { ...c, id: (e.id as string) ?? `${c.id}~`, start: at, length: c.start + c.length - at };
    return onTrack(p, t.id, (tr) => ({ ...tr, clips: sorted([...tr.clips.map((x) => (x.id === c.id ? { ...c, length: at - c.start } : x)), right]) }));
  },
  freeze: (e) => (p) => {
    const t = trackOf(p, e.clip as string);
    const c = t?.clips.find((x) => x.id === e.clip);
    const at = e.at as number;
    const n = e.length as number;
    if (!t || !c || !n || at < c.start || at >= c.start + c.length) return p;
    const end = c.start + c.length;
    const hold = { ...c, id: (e.id as string) ?? `${c.id}~held`, start: at, length: n, speed: '0', reversed: false };
    const rest = { ...c, id: at > c.start ? `${c.id}~` : c.id, start: at + n, length: end - at };
    return onTrack(p, t.id, (tr) => ({ ...tr, clips: sorted([
      ...tr.clips.flatMap((x) => (x.id !== c.id ? [x.start >= end ? { ...x, start: x.start + n } : x] : at > c.start ? [{ ...c, length: at - c.start }] : [])),
      hold, rest]) }));
  },
  shift: (e) => (p) => {
    const moved = new Set(e.clips as string[]);
    return { ...p, tracks: p.tracks.map((t) => ({ ...t, clips: sorted(t.clips.map((c) => (moved.has(c.id) ? { ...c, start: c.start + (e.by as number) } : c))) })) };
  },
  replace: (e) => (p) => ({ ...p, tracks: p.tracks.map((t) => ({ ...t, clips: t.clips.map((c) => (c.id === e.clip ? { ...c, media: e.media as string, ...(e.facts ? { facts: e.facts as Clip['facts'] } : {}) } : c)) })) }),
  move_track: (e) => (p) => {
    const t = p.tracks.find((x) => x.id === e.track);
    const rest = p.tracks.filter((x) => x.id !== e.track);
    return t ? { ...p, tracks: [...rest.slice(0, e.to as number), t, ...rest.slice(e.to as number)] } : p;
  },
  silence: (e) => (p) => ({ ...p, tracks: p.tracks.map((t) => ({ ...t, clips: t.clips.map((c) => (c.id === e.clip ? { ...c, silent: e.silent as boolean } : c)) })) }),
  delete: (e) => (p) => {
    const gone = new Set(e.clips as string[]);
    return {
      ...p,
      tracks: p.tracks.map((t) => {
        let clips = t.clips.filter((c) => !gone.has(c.id));
        if (e.ripple) {
          for (const c of [...t.clips].filter((x) => gone.has(x.id)).sort((a, b) => b.start - a.start)) {
            clips = clips.map((x) => (x.start >= c.start + c.length ? { ...x, start: x.start - c.length } : x));
          }
        }
        return { ...t, clips, transitions: t.transitions.filter((x) => !gone.has(x.left) && !gone.has(x.right)) };
      }),
    };
  },
};

/** The project as it will look after these edits, as far as the page can tell. */
export function predict(p: Project, edits: EditData[]): Project {
  return edits.reduce((acc, e) => PREDICT[e.edit]?.(e)?.(acc) ?? acc, p);
}
