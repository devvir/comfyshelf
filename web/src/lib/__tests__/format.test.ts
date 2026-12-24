import { describe, expect, it } from 'vitest';
import { count, exact, noun, things } from '../format';

describe('count', () => {
  it('reads at a glance as numbers grow', () => {
    expect([0, 624, 999, 2460, 8514, 85140, 999_999, 1_234_567].map(count)).toEqual(['0', '624', '999', '2.5K', '8.5K', '85.1K', '1M', '1.2M']);
    expect(count(null)).toBe('');
  });
  it('gives the whole number only when it was shortened', () => {
    expect(exact(624)).toBeUndefined();
    expect(exact(8514)).toBe((8514).toLocaleString());
  });
});

describe('things', () => {
  const img = { path: 'a.png' }, vid = { path: 'b.mp4' };
  it('names gallery files by what they are', () => {
    expect(noun([img])).toBe('image');
    expect(noun([vid, vid])).toBe('video');
    expect(noun([img, vid])).toBe('file');
    expect(things([img])).toBe('1 image');
    expect(things([vid, vid])).toBe('2 videos');
    expect(things([img, vid], 1)).toBe('1 file');
  });
});
