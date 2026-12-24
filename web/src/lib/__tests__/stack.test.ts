// Stacks: which images fold into one card, in what order, and what a stack shows for one layer.
import { describe, expect, it } from 'vitest';
import type { Card } from '../../api/types';
import { atLayer, inPin, layersOf, pinOf, stacks } from '../stack';

const card = (p: Partial<Card>): Card => ({
  id: 1, v: '', thumb: '', file: '', path: '', width: 1, height: 1, model: 'm', model_alias: null, loras: [], seed: 1, steps: 8, cfg: 1,
  sampler: 's', scheduler: 'k', prompt_hash: 'abcdef0123', prompt_alias: null, has_meta: 1, parse_error: null, stars: 0, auto: null, auto_state: null, family: null, family_label: null, ...p,
} as Card);

describe('stacks', () => {
  const items = [card({ id: 1, cfg: 2 }), card({ id: 2, cfg: 1 }), card({ id: 3, seed: 2, cfg: 1 }), card({ id: 4, cfg: 1.5 })];

  it('one card each without Stack by', () => {
    expect(stacks(items, []).map(s => s.cards.map(c => c.id))).toEqual([[1], [2], [3], [4]]);
  });

  it('folds images that differ only in the Stack by field, its cards in the order of their values (numbers as numbers)', () => {
    const st = stacks(items, ['cfg']);
    expect(st.map(s => s.cards.map(c => c.id))).toEqual([[2, 4, 1], [3]]);  // seed 2 is another picture
    expect(st[0].layers).toEqual(['1', '1.5', '2']);
  });

  it('two Stack by fields: every combination is one layer', () => {
    const st = stacks([...items, card({ id: 5, cfg: 1, steps: 4 })], ['cfg', 'steps']);
    expect(st[0].cards.map(c => c.id).sort()).toEqual([1, 2, 4, 5]);  // steps 4: still the same picture
    expect(st[0].layers).toHaveLength(4);
    expect(new Set(st[0].layers).size).toBe(st[0].layers.length);
  });

  it('the layers of a page: every value present, in order, the same answer for the same page', () => {
    const z = ['cfg'], a = layersOf(items, z);  // (the gallery's own Stack by, the same array each time)
    expect(a).toEqual(['1', '1.5', '2']);
    expect(layersOf(items, z)).toBe(a);
  });

  it('a layer a stack lacks: the nearest below it, else the nearest above, else none', () => {
    const [st] = stacks([card({ id: 7, cfg: 1.5 }), card({ id: 8, cfg: 3 })], ['cfg']);
    const layers = ['1', '1.5', '2', '3'];
    expect(atLayer(st, layers, '1.5')).toEqual({ card: st.cards[0], where: 'here' });
    expect(atLayer(st, layers, '2')).toEqual({ card: st.cards[0], where: 'below' });
    expect(atLayer(st, layers, '1')).toEqual({ card: st.cards[0], where: 'above' });
    expect(atLayer(st, layers, '9')).toBeNull();
  });

  it('a pinned stack takes in an image of it that arrives later, and none of another picture', () => {
    const [st] = stacks(items, ['cfg']);
    const pin = pinOf(st);
    const later = [...items, card({ id: 9, cfg: 7 }), card({ id: 10, seed: 3, cfg: 7 })];
    expect(inPin(later, ['cfg'], pin).map(c => c.id)).toEqual([2, 4, 1, 9]);
  });
});
