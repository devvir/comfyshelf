import { describe, expect, it } from 'vitest';
import { makingFirst } from '../making';

describe('makingFirst', () => {
  it('puts the cards being made before the finished ones, in each row, each group in its order', () => {
    const c = (id: string, making: boolean, row_id: string | null = null) => ({ id, making: making ? 'job-' + id : null, row_id });
    const page = [c('run1', true), c('q1', true), c('a', false), c('b', false), c('run2', true), c('c', false)];
    expect(makingFirst(page).map(x => x.id)).toEqual(['run1', 'q1', 'run2', 'a', 'b', 'c']);
    const rows = [c('a', false, 'r1'), c('j', true, 'r1'), c('b', false, 'r2'), c('k', true, 'r2')];
    expect(makingFirst(rows).map(x => x.id)).toEqual(['j', 'a', 'k', 'b']);  // within its own row
  });
});
