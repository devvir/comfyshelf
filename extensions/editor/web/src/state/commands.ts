/**
 * What the person can do, each written once: toolbar buttons and keyboard keys both call these. Each returns nothing
 * and reports what it could not do through the status line.
 */
import type { EditData } from '../api/client';
import { mediaName, num } from '../model';
import type { Editor } from './context';
import { clipAt, clipOn, rateOf, selectedClips } from './selectors';

/** An id made in the page, so a batch can refer to what it creates (the server checks it is unique). */
export function newId(prefix: string): string {
  return `${prefix}_${crypto.getRandomValues(new Uint32Array(2)).join('').slice(0, 12)}`;
}

export function canSplit(e: Editor): boolean {
  const s = e.store.get();
  return !!s.shown?.tracks.some((t) => clipAt(t, s.playhead));
}

/** Splits at the playhead: the selected clips under it, or every clip under it when none is selected. */
export function split(e: Editor): void {
  const s = e.store.get();
  if (!s.shown) return;
  const chosen = new Set(s.selection.clips);
  const under = s.shown.tracks.map((t) => clipAt(t, s.playhead)).filter((c) => c && (!chosen.size || chosen.has(c.id)));
  if (!under.length) return e.actions.say('There is no clip under the playhead to split.');
  e.actions.edit(under.map((c) => ({ edit: 'split', clip: c!.id, at: s.playhead })), 'Split');
}

/** The video clip whose frame Freeze would hold: a selected one under the playhead, else the topmost one there. */
export function freezable(e: Editor) {
  const s = e.store.get();
  if (!s.shown) return null;
  const chosen = new Set(s.selection.clips);
  const under = s.shown.tracks.filter((t) => t.kind === 'video').map((t) => clipOn(t, s.playhead))
    .filter((c) => c && c.facts.kind === 'video' && num(c.speed) !== 0);
  return under.find((c) => chosen.has(c!.id)) ?? under[under.length - 1] ?? null;
}

/** Holds the frame under the playhead for two seconds, then plays on. Later clips on that track move along. */
export function freeze(e: Editor): void {
  const c = freezable(e);
  if (!c) return e.actions.say('There is no video clip under the playhead to freeze.');
  const s = e.store.get();
  e.actions.edit([{ edit: 'freeze', clip: c.id, at: s.playhead, length: Math.round(2 * rateOf(s.shown)), id: newId('clip') }]);
}

export function remove(e: Editor): void {
  const s = e.store.get();
  const chosen = selectedClips(s).map((x) => x.clip.id);
  if (s.selection.transition) {
    e.actions.edit([{ edit: 'remove_transition', transition: s.selection.transition }]);
  } else if (chosen.length) {
    e.actions.edit([{ edit: 'delete', clips: chosen, ripple: s.ripple }]);
  } else {
    return;
  }
  e.store.set({ selection: { clips: [], transition: null } });
}

/** Two selected clips that touch on a track: blends the first into the second over half a second. */
export function addTransition(e: Editor): void {
  const pair = touchingPair(e);
  if (!pair) return e.actions.say('Select two clips that touch on a track to put a transition between them.');
  const s = e.store.get();
  const half = Math.max(1, Math.round(rateOf(s.shown) / 2));
  const length = Math.min(half, pair[0].length, pair[1].length);
  e.actions.edit([{ edit: 'add_transition', left: pair[0].id, right: pair[1].id, length, kind: s.caps?.transitions[0]?.name ?? 'dissolve' }]);
}

export function touchingPair(e: Editor) {
  const picked = selectedClips(e.store.get());
  if (picked.length !== 2 || picked[0].track.id !== picked[1].track.id) return null;
  const [a, b] = [picked[0].clip, picked[1].clip].sort((x, y) => x.start - y.start);
  return b.start === a.start + a.length && !picked[0].track.transitions.some((t) => t.left === a.id && t.right === b.id) ? [a, b] as const : null;
}

export function join(e: Editor): void {
  const pair = touchingPair(e);
  if (!pair) return;
  e.actions.edit([{ edit: 'join', left: pair[0].id, right: pair[1].id }]);
  e.store.set({ selection: { clips: [pair[0].id], transition: null } });
}

/** Adds media from the host's library at the playhead: pictures and videos on the first video track, sound on the
 * first audio track; a track of the right kind is added when there is none. */
export async function addMedia(e: Editor): Promise<void> {
  if (!e.host.pickMedia) return;
  const picked = await e.host.pickMedia('any', true);
  const s = e.store.get();
  if (!picked.length || !s.shown) return;
  const facts = await Promise.all(picked.map((m) => e.client.facts(m)));
  const edits: EditData[] = [];
  let at = s.playhead;
  const tracks = [...s.shown.tracks];
  for (const [i, media] of picked.entries()) {
    const kind = facts[i].kind === 'audio' ? 'audio' : 'video';
    let track = tracks.find((t) => t.kind === kind);
    if (!track) {
      const id = newId('track');
      edits.push({ edit: 'add_track', kind, id });
      track = { id, kind, clips: [], transitions: [], muted: false, hidden: false };
      tracks.push(track);
    }
    const id = newId('clip');
    edits.push({ edit: 'insert', track: track.id, media, facts: facts[i], at, id });
    const length = facts[i].duration ? Math.floor(num(facts[i].duration) * rateOf(s.shown)) : 5 * Math.round(rateOf(s.shown));
    at += length;
  }
  e.actions.edit(edits, picked.length > 1 ? `Add ${picked.length} clips` : `Add ${e.host.mediaName?.(picked[0]) ?? mediaName(picked[0])}`);
}

export function addTrack(e: Editor, kind: 'video' | 'audio'): void {
  e.actions.edit([{ edit: 'add_track', kind }]);
}

export function step(e: Editor, frames: number): void {
  const s = e.store.get();
  const end = Math.max(0, (s.doc?.duration ?? 1) - 1);
  e.store.set({ playhead: Math.min(end, Math.max(0, s.playhead + frames)), playing: false });
}

export function seek(e: Editor, frame: number): void {
  const end = Math.max(0, (e.store.get().doc?.duration ?? 1) - 1);
  e.store.set({ playhead: Math.min(end, Math.max(0, Math.round(frame))) });
}

export function playPause(e: Editor): void {
  e.store.set((s) => ({ playing: !s.playing && (s.doc?.duration ?? 0) > 0 }));
}

export function zoom(e: Editor, factor: number): void {
  e.store.set((s) => ({ zoom: Math.min(1200, Math.max(2, s.zoom * factor)) }));
}

/** The selected clips kept to paste, as they are now: they can be deleted meanwhile. */
export function copy(e: Editor): void {
  const picked = selectedClips(e.store.get());
  if (picked.length) e.store.set({ copied: picked.map(({ track, clip }) => ({ track: track.id, kind: track.kind, clip })) });
}

export function cut(e: Editor): void {
  if (!selectedClips(e.store.get()).length) return;
  copy(e);
  remove(e);
}

/** What was copied, put at a frame: on the tracks it came from, or the first of their kind when those are gone. */
export function paste(e: Editor, at = e.store.get().playhead): void {
  const s = e.store.get();
  if (!s.shown || !s.copied.length) return;
  const edits: EditData[] = [];
  const made = new Map<string, string>();
  const trackFor = (kind: 'video' | 'audio', wanted: string) => {
    const there = s.shown!.tracks.find((t) => t.id === wanted) ?? s.shown!.tracks.find((t) => t.kind === kind);
    if (there) return there.id;
    if (!made.has(kind)) {
      made.set(kind, newId('track'));
      edits.push({ edit: 'add_track', kind, id: made.get(kind)! });
    }
    return made.get(kind)!;
  };
  const clips = s.copied.map((x) => ({ track: trackFor(x.kind, x.track), clip: { ...x.clip, id: newId('clip') } }));
  edits.push({ edit: 'paste', clips, at });
  e.actions.edit(edits, 'Paste');
  e.store.set({ selection: { clips: clips.map((x) => x.clip.id), transition: null } });
}

/** The selected clips again, right after them. What was copied before stays copied. */
export function duplicate(e: Editor): void {
  const { copied } = e.store.get();
  const picked = selectedClips(e.store.get());
  if (!picked.length) return;
  copy(e);
  paste(e, Math.max(...picked.map((x) => x.clip.start + x.clip.length)));
  e.store.set({ copied });
}

/** A clip's own sound off, or on again. */
export function silence(e: Editor, clip: string, silent: boolean): void {
  e.actions.edit([{ edit: 'silence', clip, silent }], silent ? 'Mute' : 'Turn the sound on');
}

export function separateSound(e: Editor, clip: string): void {
  const id = newId('clip');
  e.actions.edit([{ edit: 'separate_sound', clip, id }]);
  e.store.set({ selection: { clips: [id], transition: null } });
}

/** To the nearest cut before the playhead, or after it. */
export function toCut(e: Editor, way: -1 | 1): void {
  const s = e.store.get();
  const cuts = [...new Set(s.shown?.tracks.flatMap((t) => t.clips.flatMap((c) => [c.start, c.start + c.length])) ?? [])].sort((a, b) => a - b);
  const to = way > 0 ? cuts.find((x) => x > s.playhead) : cuts.findLast((x) => x < s.playhead);
  e.store.set({ playing: false });
  if (to != null) seek(e, to);
}
