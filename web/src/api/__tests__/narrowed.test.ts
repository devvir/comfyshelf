import { describe, expect, it, vi } from 'vitest';
vi.mock('../client', () => ({ client: {}, ok: (x: unknown) => x }));
import { localPages, narrowed } from '../queries';
import type { Card, ImagesPage } from '../types';

const card = (id: number, more: Partial<Card> = {}) => ({ id, model: 'a', steps: 8, cfg: 1.5, seed: id, trashed: null, making: null, ...more }) as unknown as Card;
const page = (items: Card[]) => ({ items, total: items.length }) as unknown as ImagesPage;
const ids = (p?: ImagesPage) => p?.items.map(c => c.id);
const q = { model: [] as string[], sort: 'made', desc: true, kept: '1', trashed: '1' };

describe('a gallery page worked out from the one before (shown before the server answers)', () => {
  const p = page([card(1), card(2, { model: 'b', steps: 4 }), card(3, { trashed: 5 }), card(4, { cfg: 2 })]);

  it('a switch off takes its cards away; on, it waits for the server', () => {
    const now = narrowed(p, q, { ...q, trashed: '' });
    expect([ids(now), now?.total, localPages.has(now!)]).toEqual([[1, 2, 4], 3, true]);
    expect(narrowed(page([card(1)]), { ...q, trashed: '' }, q)).toEqual(page([card(1)]));
  });

  it('a filter narrowed keeps the cards with one of its values; widened or a range, it waits', () => {
    expect(ids(narrowed(p, q, { ...q, model: ['b'] }))).toEqual([2]);
    expect(ids(narrowed(p, { ...q, steps: ['8', '4'] }, { ...q, steps: ['4'] }))).toEqual([2]);
    expect(ids(narrowed(p, q, { ...q, cfg: ['1.5'] }))).toEqual([1, 2, 3]);
    expect(narrowed(p, { ...q, model: ['b'] }, { ...q, model: ['a', 'b'] })).toBe(p);  // widened
    expect(narrowed(p, q, { ...q, steps: ['2-6'] })).toBe(p);  // a range: the server's
    expect(narrowed(p, q, { ...q, q: 'cafe' })).toBe(p);  // text search: the server's
  });

  it('a list longer than the page: the cards that leave go at once, its order and count wait for the server', () => {
    const long = { ...p, total: 500 } as ImagesPage;
    const now = narrowed(long, q, { ...q, model: ['b'] });
    expect([ids(now), now?.total]).toEqual([[2], 500]);  // the cards that leave, leave; the count is the server's
    expect(narrowed(long, q, { ...q, sort: 'steps', desc: false })).toBe(long);  // its order: the server's
  });

  it('every type, then images only: the videos go', () => {
    const mixed = page([card(1, { path: 'a.png' }), card(2, { path: 'b.mp4' }), card(3, { path: 'c.webm' })]);
    expect(ids(narrowed(mixed, { ...q, kind: 'all' }, { ...q, kind: 'images' }))).toEqual([1]);
    expect(ids(narrowed(mixed, { ...q, kind: 'all' }, { ...q, kind: 'videos' }))).toEqual([2, 3]);
    expect(narrowed(mixed, { ...q, kind: 'images' }, { ...q, kind: 'all' })).toBe(mixed);  // widened: the server's
  });

  it('an order the cards carry reorders them; one they do not, waits', () => {
    expect(ids(narrowed(p, q, { ...q, sort: 'steps', desc: false }))).toEqual([2, 1, 3, 4]);
    expect(ids(narrowed(p, q, { ...q, sort: 'cfg', desc: true }))).toEqual([4, 1, 2, 3]);
    expect(narrowed(p, { ...q, sort: 'steps' }, q)).toBe(p);  // made: not on the cards
  });
});
