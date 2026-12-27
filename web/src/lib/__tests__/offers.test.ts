// What one extension offers another (lib/points.ts): there while it runs, gone with it.
import { expect, it } from 'vitest';
import { contribute, offeredBy, onPoints } from '../points';

it('an extension\'s offers are there while it runs, and whoever listens is told when they come and go', () => {
  let told = 0;
  const stop = onPoints(() => { told += 1; });
  expect(offeredBy('models3d')).toBeNull();
  const offers = { make: () => 'made' };
  contribute('models3d', { offers, kinds: [] });
  expect(offeredBy('models3d')).toBe(offers);
  expect(offeredBy('another')).toBeNull();
  contribute('plain', { tools: [] });
  expect(offeredBy('plain')).toBeNull();  // one that offers nothing
  contribute('models3d', null);
  expect(offeredBy('models3d')).toBeNull();
  expect(told).toBe(3);
  stop();
  contribute('plain', null);
});
