// A movie's script as it is written on the page (page/draft.ts).
import { expect, test } from 'vitest';
import { divided, draftOf, identified, merged, newMember, newScene, newShot, renamed, taken, type Draft } from '../page/draft';
import type { Brief, Movie } from '../page/types';

const draft = (x: Partial<Draft>): Draft => ({ title: '', story: '', look: '', language: 'en', path: '', settings: {}, music: false, keep: false, longest: 15, brief: { kind: '', tone: '' } as Brief, official: true, cast: [], scenes: [], ...x });
const scene = (id: number, text: string, x = {}) => ({ ...newScene(), key: `scene-${id}`, id, shots: [newShot(text)], ...x });
const texts = (d: Draft) => d.scenes.map(s => [s.id, s.shots.map(x => x.text).join('|')]);

test('somebody given another name is called so everywhere, except in what is said aloud', () => {
  const d = draft({ story: 'Paula, and Paulas.', cast: [newMember({ name: 'Paula' })], scenes: [{ ...newScene("Paula's room"), shots: [newShot('Paula waits. "Paula!" says George.')] }] });
  const now = renamed(d, 'Paula', 'Ana');
  expect([now.story, now.scenes[0].place, now.scenes[0].shots[0].text]).toEqual(['Ana, and Paulas.', "Ana's room", 'Ana waits. "Paula!" says George.']);
  expect(renamed(d, '', 'Ana')).toBe(d);
  expect(renamed(draft({ story: 'José llega.' }), 'José', 'C. (Che) $1').story).toBe('C. (Che) $1 llega.');
});

test('a scene too long is divided between its shots, each part in the same place', () => {
  const parts = divided({ ...newScene('A road'), id: 7, shots: ['a', 'b', 'c', 'd'].map(newShot) }, [6, 6, 6, 9], 15);
  expect(parts.map(p => [p.id, p.place, p.shots.map(x => x.text)])).toEqual([[7, 'A road', ['a', 'b']], [undefined, 'A road', ['c', 'd']]]);
});

test('a scene saved keeps the id it was given, moved or removed meanwhile', () => {
  const [a, b, c] = [newScene('a'), newScene('b'), newScene('c')];
  const saved = { scenes: [{ id: 1 }, { id: 2 }] } as Movie;
  const now = identified(draft({ scenes: [b, a, c] }), [a.key, b.key], saved);
  expect(now.scenes.map(x => x.id)).toEqual([2, 1, undefined]);
});

test('people taken from a picture join the cast; somebody of it is changed in place, and the script with them', () => {
  const picture = { id: 9, thumb: '/thumb/9', file: '/file/9' };
  const d = draft({ story: 'Person 1 waits.', cast: [newMember({ name: 'Person 1', picture: 9 }), newMember({ name: 'Person 3' })] });
  const now = taken(d, [{ at: 0, name: 'Ana', what: 'woman', box: [0, 0, 0.5, 1], picture }, { at: null, name: '', what: '', box: [0.5, 0, 0.5, 1], picture }]);
  expect(now.story).toBe('Ana waits.');
  expect(now.cast.map(m => [m.name, m.what, m.picture, m.box])).toEqual([['Ana', 'woman', 9, [0, 0, 0.5, 1]], ['Person 3', '', null, null], ['Person 4', 'person', 9, [0.5, 0, 0.5, 1]]]);
  expect(now.cast[0].thumb).toBe('/api/x/movies/faces/9?box=0,0,0.5,1');
});

test('a scene written on the server while another is typed: both stay', () => {
  const base = draft({ story: 'a', brief: { kind: '', tone: '' } as Brief, scenes: [scene(1, 'one'), scene(2, '')] });
  const mine = { ...base, story: 'a b', brief: { ...base.brief, tone: 'sad' }, scenes: [scene(1, 'one, typed'), scene(2, '')] };
  const theirs = { ...base, title: 'Late', brief: { ...base.brief, kind: 'soap' }, scenes: [scene(1, 'one'), scene(2, 'written', { place: 'A road' })] };
  const now = merged(base, mine, theirs);
  expect([now.title, now.story, now.brief.tone, now.brief.kind]).toEqual(['Late', 'a b', 'sad', 'soap']);
  expect(texts(now)).toEqual([[1, 'one, typed'], [2, 'written']]);
  expect(now.scenes[1].place).toBe('A road');
});

test('scenes added, taken out and moved on either side', () => {
  const base = draft({ scenes: [scene(1, 'one'), scene(2, 'two'), scene(3, 'three')] }), added = { ...newScene(), shots: [newShot('mine')] };
  const mine = { ...base, scenes: [scene(1, 'one'), added, scene(2, 'two'), scene(3, 'three, typed')] };
  expect(texts(merged(base, mine, { ...base, scenes: [scene(1, 'one'), scene(4, 'new'), scene(2, 'two')] }))).toEqual([[1, 'one'], [4, 'new'], [undefined, 'mine'], [2, 'two'], [undefined, 'three, typed']]);
  expect(texts(merged(base, { ...base, scenes: [scene(3, 'three'), scene(1, 'one')] }, { ...base, scenes: [scene(1, 'one'), scene(2, 'two'), scene(3, 'better')] }))).toEqual([[3, 'better'], [1, 'one']]);
  expect(texts(merged(base, { ...base, story: 'x' }, { ...base, scenes: [scene(3, 'three'), scene(1, 'one'), scene(2, 'two')] }))).toEqual([[3, 'three'], [1, 'one'], [2, 'two']]);
});

test('who the language model adds joins who is typed here, and a look it gives somebody stays', () => {
  const ana = newMember({ name: 'Ana', thumb: '/t' }), base = draft({ cast: [ana] });
  const now = merged(base, { ...base, cast: [{ ...ana, thumb: undefined, voice: 'low' }, newMember({ name: 'Bea' })] }, { ...base, cast: [{ ...ana, look: 'tall' }, newMember({ name: 'John' })] });
  expect(now.cast.map(x => [x.name, x.look, x.voice])).toEqual([['Ana', 'tall', 'low'], ['Bea', '', ''], ['John', '', '']]);
});

test('a scene keeps its name on the page when the server says its script again', () => {
  const had = draft({ scenes: [{ ...newScene(), key: 'new-9', id: 5 }] });
  const m = { cast: [], brief: {}, scenes: [{ id: 5, place: '', about: '', planned: 8, still: null, shots: [{ text: 'a', seconds: null, fixed: false, lasts: 3, size: 'wide' }] }, { id: 6, shots: [] }] } as unknown as Movie;
  expect(draftOf(m, had).scenes.map(x => x.key)).toEqual(['new-9', 'scene-6']);
  expect(draftOf(m).scenes[0]).toMatchObject({ seconds: 8, shots: [{ text: 'a', size: 'wide' }] });
});
