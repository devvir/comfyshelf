import { describe, expect, it } from 'vitest';
import { ApiError, type Client, type EditData } from '../api/client';
import { Actions } from '../state/actions';
import { Store } from '../state/store';
import { clip, doc, project } from './fixtures';

function fakeClient(answer: (edits: EditData[], revision: number) => Promise<ReturnType<typeof doc>>) {
  const seen: number[] = [];
  const client = {
    capabilities: async () => ({ edits: [], effects: [], transitions: [], preview: { section_seconds: 2 } }),
    get: async () => doc(project([clip('a', 0, 60), clip('b', 60, 60)])),
    edit: async (_id: string, edits: EditData[], revision: number) => { seen.push(revision); return answer(edits, revision); },
  } as unknown as Client;
  return { client, seen };
}

const settle = () => new Promise((r) => setTimeout(r, 0));

describe('edits on their way', () => {
  it('show at once, go one at a time on the revision before them, and end as the server says', async () => {
    let resolve!: () => void;
    const gate = new Promise<void>((r) => { resolve = r; });
    const { client, seen } = fakeClient(async (_edits, revision) => {
      await gate;
      return doc(project([clip('a', 0, 60), clip('b', 100 + revision, 60)]), revision + 1);
    });
    const store = new Store();
    const actions = new Actions(store, client);
    await actions.open('p');
    actions.edit([{ edit: 'move', clip: 'b', start: 200 }]);
    actions.edit([{ edit: 'move', clip: 'a', start: 300 }]);
    expect(store.get().shown!.tracks[0].clips.map((c) => c.start)).toEqual([200, 300]);  // both shown before any answer
    expect(store.get().sending).toBe(2);
    resolve();
    await settle(); await settle(); await settle();
    expect(seen).toEqual([0, 1]);
    expect(store.get().doc!.revision).toBe(2);
    expect(store.get().shown).toBe(store.get().doc!.project);
    expect(store.get().sending).toBe(0);
  });

  it('a refused edit is taken back with the reason; a conflict drops what was built on the old project', async () => {
    const { client } = fakeClient(async (edits) => {
      if (edits[0].edit === 'split') throw new ApiError(422, 'A clip can only be split inside it, not at its edges.');
      const now = doc(project([clip('a', 0, 30)]), 9);
      throw new ApiError(409, 'The project was changed elsewhere. It has been reloaded.', now);
    });
    const store = new Store();
    const actions = new Actions(store, client);
    await actions.open('p');
    const before = store.get().shown;
    actions.edit([{ edit: 'split', clip: 'a', at: 0 }]);
    await settle(); await settle();
    expect(store.get().shown).toEqual(before);
    expect(store.get().message).toEqual({ text: 'A clip can only be split inside it, not at its edges.', tone: 'error' });
    actions.edit([{ edit: 'move', clip: 'a', start: 10 }]);
    actions.edit([{ edit: 'move', clip: 'b', start: 400 }]);
    await settle(); await settle(); await settle();
    expect(store.get().doc!.revision).toBe(9);
    expect(store.get().shown!.tracks[0].clips.map((c) => c.id)).toEqual(['a']);
  });
});
