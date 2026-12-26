import { describe, expect, it } from 'vitest';
import type { EditData } from '../api/client';
import { copy, cut, duplicate, paste, toCut } from '../state/commands';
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
