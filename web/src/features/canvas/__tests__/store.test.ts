import { describe, expect, it } from 'vitest';
import { empty, move } from '../doc';
import { canvas, commit, edit, redo, undo } from '../store';

describe('canvas history', () => {
  it('undoes and redoes edits, typing in one field as one', () => {
    canvas().set({ wf: { ...empty(), nodes: [{ id: 1, type: 'X', pos: [0, 0], widgets_values: ['a'] }] }, past: [], future: [] });
    const start = canvas().wf;
    edit(w => move(w, 1, [5, 5]));
    commit({ ...canvas().wf, nodes: [{ ...canvas().wf.nodes[0], widgets_values: ['ab'] }] }, 'w:1:0');
    commit({ ...canvas().wf, nodes: [{ ...canvas().wf.nodes[0], widgets_values: ['abc'] }] }, 'w:1:0');
    expect(canvas().past).toHaveLength(2);
    undo();
    expect(canvas().wf.nodes[0].widgets_values).toEqual(['a']);
    expect(canvas().wf.nodes[0].pos).toEqual([5, 5]);
    undo();
    expect(canvas().wf).toBe(start);
    redo(); redo();
    expect(canvas().wf.nodes[0].widgets_values).toEqual(['abc']);
    expect(canvas().future).toHaveLength(0);
  });
});
