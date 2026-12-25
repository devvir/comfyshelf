import { expect, it } from 'vitest';
import '../commands';
import '../keys';
import { AREAS, commands, comboOf, readable } from '../../lib/shortcuts';

it('every command has an area, an id and a name of its own, and no two of an area come with the same keys', () => {
  const all = commands(), ids = all.map(c => c.id), taken = new Map<string, string>();
  expect(all.length).toBeGreaterThan(150);
  expect(ids.filter((x, i) => ids.indexOf(x) !== i)).toEqual([]);
  for (const c of all) {
    expect(AREAS.some(a => a.id === c.area), c.id).toBe(true);
    expect(c.label, c.id).toBeTruthy();
    for (const k of c.keys ?? []) {
      const at = `${c.area} ${k}`;
      expect(taken.get(at), `${c.id} and ${taken.get(at)}: ${readable(k)}`).toBeUndefined();
      taken.set(at, c.id);
    }
  }
});

it('the keys commands come with are written as they are read from the keyboard', () => {
  for (const c of commands()) for (const k of c.keys ?? []) {
    const parts = k.split(/\+(?!$)/), key = parts.pop()!, has = (m: string) => parts.includes(m);
    expect(comboOf({ key: key === 'Space' ? ' ' : key, code: '', ctrlKey: has('Ctrl'), metaKey: false, altKey: has('Alt'), shiftKey: has('Shift') }), c.id).toBe(k);
  }
});
