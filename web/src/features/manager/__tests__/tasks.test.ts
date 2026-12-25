import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { expect, it } from 'vitest';
import { task } from '../BuildLog';

it('every task the builder starts has its own words', () => {
  const builder = readFileSync(resolve(process.cwd(), '../builder/builder.py'), 'utf8');
  const tasks = [...builder.matchAll(/_start\("([a-z]+)"/g)].map(m => m[1]);
  expect(tasks.length).toBeGreaterThan(5);
  expect(tasks.filter(t => task(t).doing === 'Working')).toEqual([]);
});
