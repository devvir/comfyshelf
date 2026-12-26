// A movie's script as it is written on the page (page/draft.ts).
import { expect, test } from 'vitest';
import { divided, identified, newMember, newScene, newShot, renamed, type Draft } from '../../../../extensions/movies/page/draft';
import type { Movie } from '../../../../extensions/movies/page/types';

const draft = (x: Partial<Draft>): Draft => ({ title: '', story: '', look: '', language: 'en', path: '', settings: {}, music: false, keep: false, cast: [], scenes: [], ...x });

test('somebody given another name is called so everywhere, except in what is said aloud', () => {
  const d = draft({ story: 'Paula, and Paulas.', cast: [newMember({ name: 'Paula' })], scenes: [{ ...newScene("Paula's room"), shots: [newShot('Paula waits. "Paula!" says George.')] }] });
  const now = renamed(d, 'Paula', 'Ana');
  expect([now.story, now.scenes[0].place, now.scenes[0].shots[0].text]).toEqual(['Ana, and Paulas.', "Ana's room", 'Ana waits. "Paula!" says George.']);
  expect(renamed(d, '', 'Ana')).toBe(d);
  expect(renamed(draft({ story: 'José llega.' }), 'José', 'C. (Che) $1').story).toBe('C. (Che) $1 llega.');
});

test('a scene too long is divided between its shots, each part in the same place', () => {
  const parts = divided({ ...newScene('A road'), id: 7, shots: ['a', 'b', 'c', 'd'].map(newShot) }, [6, 6, 6, 9]);
  expect(parts.map(p => [p.id, p.place, p.shots.map(x => x.text)])).toEqual([[7, 'A road', ['a', 'b']], [undefined, 'A road', ['c', 'd']]]);
});

test('a scene saved keeps the id it was given, moved or removed meanwhile', () => {
  const [a, b, c] = [newScene('a'), newScene('b'), newScene('c')];
  const saved = { scenes: [{ id: 1 }, { id: 2 }] } as Movie;
  const now = identified(draft({ scenes: [b, a, c] }), [a.key, b.key], saved);
  expect(now.scenes.map(x => x.id)).toEqual([2, 1, undefined]);
});
