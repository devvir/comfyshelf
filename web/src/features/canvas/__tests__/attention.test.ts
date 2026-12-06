import { expect, test } from 'vitest';
import { weigh } from '../attention';

test('a prompt\'s words weigh more or less, as ComfyUI writes it', () => {
  const t = 'a red car, at night';
  expect(weigh(t, 2, 9, true)).toEqual({ text: 'a (red car:1.05), at night', start: 3, end: 10 });   // a selection
  expect(weigh(t, 4, 4, true).text).toBe('a (red:1.05) car, at night');                             // the word at the cursor
  const once = weigh(t, 2, 9, true), twice = weigh(once.text, once.start, once.end, true);
  expect(twice.text).toBe('a (red car:1.1), at night');
  const back = weigh(weigh(twice.text, twice.start, twice.end, false).text, 3, 10, false);
  expect(back).toEqual({ text: t, start: 2, end: 9 });                                              // at 1 again: no brackets
  expect(weigh(t, 2, 9, false).text).toBe('a (red car:0.95), at night');
  expect(weigh('  ', 1, 1, true).text).toBe('  ');                                                  // nothing there
});
