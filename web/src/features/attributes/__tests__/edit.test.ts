import { describe, expect, it } from 'vitest';
import type { Card } from '../../../api/types';
import type { Attribute } from '../api';
import { inMenu, inWindow, startOf } from '../Edit';

const attr = (x: Partial<Attribute>) => ({ id: 'a', key: 'a', label: 'A', type: 'text', many: false, on_prompt: true, settable: true, options: {},
  show: { sidebar: null, menu: null, panel: true, card: false, create: false, axis: false }, ...x }) as unknown as Attribute;
const card = (attrs: Record<string, { value: unknown; own: boolean }>) => ({ attrs }) as unknown as Card;

describe('the Attributes window', () => {
  it('starts from the images\' value, or says they differ', () => {
    const coll = attr({ id: 'collection', options: { default: 'default' } });
    expect(startOf(coll, [card({ collection: { value: 'park', own: false } }), card({ collection: { value: 'park', own: true } })])).toEqual({ value: 'park', mixed: false });
    expect(startOf(coll, [card({ collection: { value: 'park', own: false } }), card({ collection: { value: 'town', own: false } })])).toEqual({ value: '', mixed: true });
    expect(startOf(coll, [card({ collection: { value: 'default', own: false } })])).toEqual({ value: '', mixed: false });  // the default shows as empty
    const tags = attr({ id: 'tags', many: true });
    expect(startOf(tags, [card({ tags: { value: ['a', 'b'], own: false } }), card({})])).toEqual({ value: [], mixed: true });
  });
  it('lists what the side panel shows, but not what is in the menu; jobs give any of them', () => {
    const all = [attr({ id: 'tags' }), attr({ id: 'age', on_prompt: false, show: { sidebar: null, menu: 5, panel: true, card: false, create: false, axis: false } }),
      attr({ id: 'hidden', show: { sidebar: null, menu: null, panel: false, card: false, create: false, axis: false } }), attr({ id: 'made', settable: false })];
    expect(inWindow(all).map(a => a.id)).toEqual(['tags']);  // age is in the menu: not here too
    expect(inWindow(all, true).map(a => a.id)).toEqual(['tags']);
    expect(inMenu(all).map(a => a.id)).toEqual(['age']);
    expect(inMenu(all, true).map(a => a.id)).toEqual(['age']);
  });
});
