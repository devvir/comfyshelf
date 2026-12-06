import { expect, test } from 'vitest';
import { evaluate } from '../molecules/math';

test('a typed number may be a sum, as in ComfyUI', () => {
  expect(evaluate('512*2')).toBe(1024);
  expect(evaluate(' (4 + 4) ^ 2 ')).toBe(64);
  expect(evaluate('1/4')).toBe(0.25);
  expect(evaluate('-0.5')).toBe(-0.5);
  expect(evaluate('2^3^2')).toBe(512);
  expect(evaluate('10 % 4 - -1')).toBe(3);
  expect(evaluate('')).toBeUndefined();
  expect(evaluate('abc')).toBeUndefined();
  expect(evaluate('1/0')).toBeUndefined();
  expect(evaluate('(1+2')).toBeUndefined();
  expect(evaluate('1e3')).toBe(1000);
});
