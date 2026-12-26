import { describe, expect, it } from 'vitest';
import { edgeRange, snapMove, snapPoints, snapTo } from '../timeline/limits';
import { clip, project } from './fixtures';

describe('how far an edge can go', () => {
  const a = clip('a', 0, 60, { source_in: '1/1' });  // shows source 1 s to 3 s of 10 s
  const b = clip('b', 90, 30);
  const t = project([a, b]).tracks[0];

  it('stops at the source and, without ripple, at the neighbour', () => {
    expect(edgeRange(t, a, 'start', 30, false)).toEqual({ min: 0, max: 59 });   // 1 s of source before: 30 frames, but not before 0
    expect(edgeRange(t, a, 'end', 30, false)).toEqual({ min: 1, max: 90 });     // the next clip starts at 90
    expect(edgeRange(t, a, 'end', 30, true)).toEqual({ min: 1, max: 270 });     // ripple: up to the source's end (7 s more)
  });

  it('lets a held frame last as long as wanted, even at the end of its source', () => {
    const h = clip('h', 100, 30, { source_in: '10/1', speed: '0' });
    const only = project([h]).tracks[0];
    expect(edgeRange(only, h, 'end', 30, true).max).toBeGreaterThan(1e6);
    expect(edgeRange(only, h, 'start', 30, false).min).toBe(0);
  });

  it('counts the source the other way round for a reversed clip, and in its own time for a fast one', () => {
    const r = clip('r', 100, 60, { source_in: '1/1', reversed: true });
    const only = project([r]).tracks[0];
    expect(edgeRange(only, r, 'start', 30, true).min).toBe(100 - 210);  // its start shows 3 s: 7 s of source after it
    expect(edgeRange(only, r, 'end', 30, true).max).toBe(160 + 30);     // its end shows 1 s: 1 s before it
    const fast = clip('f', 0, 30, { speed: '2/1' });                    // 2 s of source in 30 frames
    expect(edgeRange(project([fast]).tracks[0], fast, 'end', 30, true).max).toBe(150);  // 8 s more at 2x is 120 frames
  });
});

describe('snapping', () => {
  it('pulls to the nearest point within reach, from either end of a moved clip', () => {
    expect(snapTo(103, [100, 200], 5)).toBe(100);
    expect(snapTo(110, [100, 200], 5)).toBe(110);
    expect(snapMove(52, 50, [0, 100], 5)).toBe(50);   // its end lands on 100
    expect(snapMove(3, 50, [0, 100], 5)).toBe(0);
  });

  it('offers every other clip edge and the playhead', () => {
    const p = project([clip('a', 0, 60), clip('b', 90, 30)]);
    expect(snapPoints(p, 75, 'b').sort((x, y) => x - y)).toEqual([0, 60, 75]);
  });
});
