import { describe, expect, it } from 'vitest';
import { predict } from '../state/predict';
import { clip, project } from './fixtures';

const spans = (p: ReturnType<typeof project>) => p.tracks[0].clips.map((c) => [c.id, c.start, c.start + c.length]);

describe('what the page shows before the server answers', () => {
  const p = project([clip('a', 0, 60), clip('b', 60, 60), clip('c', 150, 30)]);

  it('moves, splits and trims clips as the server will', () => {
    expect(spans(predict(p, [{ edit: 'move', clip: 'c', start: 200 }]))).toEqual([['a', 0, 60], ['b', 60, 120], ['c', 200, 230]]);
    expect(spans(predict(p, [{ edit: 'split', clip: 'a', at: 20, id: 'a2' }]))).toEqual([['a', 0, 20], ['a2', 20, 60], ['b', 60, 120], ['c', 150, 180]]);
    expect(spans(predict(p, [{ edit: 'trim', clip: 'b', edge: 'end', to: 100, ripple: true }]))).toEqual([['a', 0, 60], ['b', 60, 100], ['c', 130, 160]]);
    expect(spans(predict(p, [{ edit: 'trim', clip: 'b', edge: 'start', to: 70, ripple: false }]))).toEqual([['a', 0, 60], ['b', 70, 120], ['c', 150, 180]]);
  });

  it('closes the gap of a deleted clip with ripple, and leaves an edit it cannot tell alone', () => {
    expect(spans(predict(p, [{ edit: 'delete', clips: ['b'], ripple: true }]))).toEqual([['a', 0, 60], ['c', 90, 120]]);
    expect(predict(p, [{ edit: 'add_effect', clip: 'a', kind: 'color' }])).toBe(p);
  });
});
