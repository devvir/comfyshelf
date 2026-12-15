import { describe, expect, it } from 'vitest';
import { matches, rank } from '../match';

describe('matching', () => {
  it('takes the parts of a path, in order, each anywhere in its part', () => {
    expect(matches('out/dre', 'outdoors/dresses')).toBe(true);
    expect(matches('out/dre', 'outdoors/summer/dresses')).toBe(true);
    expect(matches('o/d', 'outdoors/dresses')).toBe(true);
    expect(matches('dre/out', 'outdoors/dresses')).toBe(false);
    expect(matches('out/', 'outdoors/dresses')).toBe(true);
  });
  it('needs every word, in any order, in any case and accent', () => {
    expect(matches('Park out', 'outdoors/park')).toBe(true);
    expect(matches('cafe', 'Café scenes')).toBe(true);
    expect(matches('park beach', 'outdoors/park')).toBe(false);
  });
  it('ranks closer matches first; letters in order only in lists, and last', () => {
    const r = (q: string, t: string) => rank(q, t, true);
    expect(r('park', 'park')).toBe(0);
    expect(r('park', 'parking lot')).toBe(1);
    expect(r('park', 'outdoors/park')).toBe(2);
    expect(r('ark', 'outdoors/park')).toBe(3);
    expect(r('outdoors/pa', 'outdoors/park')).toBe(1);  // in the text as typed
    expect(r('ou/pa', 'outdoors/park')).toBe(4);
    expect(r('odrs', 'outdoors')).toBe(5);
    expect(rank('odrs', 'outdoors')).toBeNull();
  });
});
