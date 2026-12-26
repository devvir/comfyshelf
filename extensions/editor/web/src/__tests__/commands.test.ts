import { describe, expect, it } from 'vitest';
import type { EditData } from '../api/client';
import { addSound, addTitle, copy, cut, duplicate, moveTrack, paste, setFade, toCut } from '../state/commands';
import type { Editor } from '../state/context';
import { Store } from '../state/store';
import { clip, doc, project } from './fixtures';

function editor() {
  const p = project([clip('a', 0, 60), clip('b', 60, 60), clip('c', 150, 30)]), sent: EditData[][] = [];
  const store = new Store();
  store.set({ doc: doc(p), shown: p });
  const choose = (...clips: string[]) => store.set({ selection: { clips, transition: null } });
  return { e: { store, actions: { edit: (x: EditData[]) => sent.push(x), say: () => undefined } } as unknown as Editor, store, sent, choose };
}
type Pasted = { at: number; clips: { track: string; clip: { id: string; start: number } }[] };

describe('copying clips', () => {
  it('pastes what was copied at the playhead, on its track, as new clips that are then selected', () => {
    const { e, store, sent, choose } = editor();
    choose('a', 'b'); copy(e); store.set({ playhead: 130 }); paste(e);
    const [edit] = sent[0] as unknown as Pasted[];
    expect([edit.at, edit.clips.map((x) => x.track), edit.clips.map((x) => x.clip.start)]).toEqual([130, ['v1', 'v1'], [0, 60]]);
    expect(store.get().selection.clips).toEqual(edit.clips.map((x) => x.clip.id));
    expect(edit.clips.some((x) => ['a', 'b'].includes(x.clip.id))).toBe(false);
  });
  it('a clip that is cut can still be pasted; with its track gone, on another of its kind or a new one', () => {
    const { e, store, sent, choose } = editor();
    choose('c'); cut(e);
    expect(sent[0][0]).toMatchObject({ edit: 'delete', clips: ['c'] });
    store.set({ shown: { ...store.get().shown!, tracks: [] } });
    paste(e, 5);
    expect(sent[1].map((x) => x.edit)).toEqual(['add_track', 'paste']);
    expect((sent[1][1] as unknown as Pasted).clips[0].track).toBe(sent[1][0].id);
  });
  it('a duplicate goes right after, and what was copied stays copied', () => {
    const { e, store, sent, choose } = editor();
    choose('c'); copy(e); choose('a'); duplicate(e);
    expect((sent[0][0] as unknown as Pasted).at).toBe(60);
    expect(store.get().copied.map((x) => x.clip.id)).toEqual(['c']);
  });
});

it('goes from cut to cut', () => {
  const { e, store } = editor();
  const seen = [1, 1, 1, 1, -1].map((way) => { toCut(e, way as 1 | -1); return store.get().playhead; });
  expect(seen).toEqual([60, 120, 150, 179, 150]);
});

describe('a title', () => {
  it('goes on a track over the video there is, new when none has room', () => {
    const { e, store, sent } = editor();
    addTitle(e);
    expect(sent[0].map((x) => x.edit)).toEqual(['add_track', 'insert', 'add_effect']);
    expect(sent[0][1]).toMatchObject({ track: sent[0][0].id, media: 'color:#00000000', at: 0, length: 120 });
    const p = store.get().shown!;
    store.set({ shown: { ...p, tracks: [...p.tracks, { ...p.tracks[0], id: 'v2', clips: [] }] }, playhead: 30 });
    addTitle(e);
    expect(sent[1].map((x) => x.edit)).toEqual(['insert', 'add_effect']);
    expect(sent[1][0]).toMatchObject({ track: 'v2', at: 30 });
  });
  it('fades by its text, a video by its Fade, which goes when there is nothing left of it', () => {
    const { e, store, sent } = editor(), p = store.get().shown!;
    const put = (more: object) => store.set({ shown: { ...p, tracks: [{ ...p.tracks[0], clips: [clip('a', 0, 60, more)] }] } });
    setFade(e, 'a', 'fade_in', 1);
    expect(sent[0]).toEqual([{ edit: 'add_effect', clip: 'a', kind: 'fade', params: { fade_in: 1 } }]);
    put({ effects: [{ id: 'f', kind: 'fade', params: { fade_in: 1, fade_out: 0 } }] });
    setFade(e, 'a', 'fade_in', 0);
    expect(sent[1][0]).toMatchObject({ edit: 'remove_effect', effect: 'f' });
    put({ media: 'color:#00000000', effects: [{ id: 't', kind: 'text', params: { fade_in: 1, fade_out: 0 } }] });
    setFade(e, 'a', 'fade_in', 0);
    expect(sent[2][0]).toMatchObject({ edit: 'set_effect', effect: 't', params: { fade_in: 0 } });
  });
});

it('music goes from the playhead to the end of the video at most, on an audio track with room', async () => {
  const { e, store, sent } = editor();
  (e as unknown as { client: object }).client = { facts: async () => ({ kind: 'audio', duration: '60/1', rate: null, width: 0, height: 0, has_audio: true }) };
  store.set({ playhead: 100 });
  const done = addSound(e);
  store.get().pickingSound!('sounds:0/song.mp3');
  await done;
  expect(sent[0].map((x) => x.edit)).toEqual(['add_track', 'insert']);
  expect(sent[0][1]).toMatchObject({ track: sent[0][0].id, at: 100, length: 80, media: 'sounds:0/song.mp3' });
  const none = addSound(e);
  store.get().pickingSound!(null);
  await none;
  expect(sent.length).toBe(1);
});

it('a track changes places with its neighbour of the same kind, as listed', () => {
  const { e, store, sent } = editor(), p = store.get().shown!, t = (id: string, kind: 'video' | 'audio') => ({ ...p.tracks[0], id, kind, clips: [] });
  store.set({ shown: { ...p, tracks: [t('v1', 'video'), t('a1', 'audio'), t('v2', 'video'), t('a2', 'audio')] } });
  moveTrack(e, 'v2', 1); moveTrack(e, 'a2', -1); moveTrack(e, 'v2', -1); moveTrack(e, 'v1', 1);  // the last two are at the end of theirs
  expect(sent).toEqual([[{ edit: 'move_track', track: 'v2', to: 0 }], [{ edit: 'move_track', track: 'a2', to: 1 }]]);
});
