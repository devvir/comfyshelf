import { describe, expect, it } from 'vitest';
import { fraction, mediaName, sourceAt, timecode, colour, colourOf, frameOf } from '../model';
import { clip } from './fixtures';

describe('readings of the project', () => {
  it('writes times as minutes, seconds and frames', () => {
    expect(timecode(0, 30)).toBe('0:00.00');
    expect(timecode(95, 30)).toBe('0:03.05');
    expect(timecode(30 * 61 + 29, 30)).toBe('1:01.29');
    expect(timecode(30, 30000 / 1001)).toBe('0:01.00');
  });

  it('finds the source moment under a frame, forwards, backwards and faster', () => {
    expect(sourceAt(clip('a', 0, 30, { source_in: '2/1' }), 15, 30)).toBeCloseTo(2.5);
    expect(sourceAt(clip('a', 0, 30, { source_in: '2/1', reversed: true }), 0, 30)).toBeCloseTo(3);
    expect(sourceAt(clip('a', 0, 30, { speed: '2/1' }), 15, 30)).toBeCloseTo(1);
  });

  it('keeps speeds exact and names media by file', () => {
    expect(fraction(1.5)).toBe('3/2');
    expect(fraction(0.25)).toBe('1/4');
    expect(fraction(2)).toBe('2/1');
    expect(mediaName('library:edits/My trip.mp4')).toBe('My trip.mp4');
  });
});

it('reads a time as it is typed', () => {
  expect(['5', '1:05', '1:05.12', '1:00:00', ' 2.03 ', '0:01,04'].map((t) => frameOf(t, 30))).toEqual([150, 1950, 1962, 108000, 63, 34]);
  expect(['', 'x', '1:', '-3', '1:2:3:4'].map((t) => frameOf(t, 30))).toEqual([null, null, null, null, null]);
});
it('a plain colour is media of its own', () => {
  expect(colour('#ff8800', 0.5)).toBe('color:#ff880080');
  expect(colourOf('color:#ff880000')).toEqual({ colour: '#ff8800', solid: 0 });
  expect([colourOf('color:#ff8800')?.solid, colourOf('output:a.mp4')]).toEqual([1, null]);
});
