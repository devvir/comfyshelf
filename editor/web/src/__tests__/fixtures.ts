import type { Clip, DocView, Project } from '../model';

export const facts = { kind: 'video' as const, duration: '10/1', rate: '30/1', width: 640, height: 360, has_audio: true };

export function clip(id: string, start: number, length: number, more: Partial<Clip> = {}): Clip {
  return { id, media: `lib:${id}.mp4`, facts, start, length, source_in: '0/1', speed: '1/1', reversed: false, effects: [], ...more };
}

export function project(clips: Clip[], transitions: Project['tracks'][0]['transitions'] = []): Project {
  return { id: 'p', name: 'Test', width: 640, height: 360, rate: '30/1', sample_rate: 48000,
    tracks: [{ id: 'v1', kind: 'video', clips, transitions, muted: false, hidden: false }] };
}

export function doc(p: Project, revision = 0): DocView {
  return { project: p, revision, duration: Math.max(0, ...p.tracks.flatMap((t) => t.clips.map((c) => c.start + c.length))), undo: null, redo: null, look: '' };
}
