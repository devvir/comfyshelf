import { expect, test } from 'vitest';
import { moved, resized } from '../molecules/BoxPicker';

test('a box moved or resized stays inside the picture, and never turns inside out', () => {
  expect(moved([0.5, 0.5, 0.4, 0.4], 0.3, -0.9)).toEqual([0.6, 0, 0.4, 0.4]);
  expect(resized([0.2, 0.2, 0.4, 0.4], 'se', 0.9, 0.1)).toEqual([0.2, 0.2, 0.8, 0.5]);
  expect(resized([0.2, 0.2, 0.4, 0.4], 'nw', 0.9, -0.9)).toEqual([0.57, 0, 0.03, 0.6]);
  expect(resized([0.2, 0.2, 0.4, 0.4], 'n', 0.3, 0.1)).toEqual([0.2, 0.3, 0.4, 0.3]);
});
