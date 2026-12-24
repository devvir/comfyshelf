import { describe, expect, it } from 'vitest';
import type { Inspection } from '../../../api/types';
import { flawsBy } from '../modules/core_inspection';
import { textOf } from '../ui';
import type { Attribute } from '../api';

const found = [
  { checker: 'counts', label: 'Counts', verdict: 'flagged', flaws: ['hands', 'face'], said: '' },
  { checker: 'vision', label: 'Vision', verdict: 'flagged', flaws: ['face'], said: '' },
  { checker: 'hadm', label: 'HADM', verdict: 'clean', flaws: ['anatomy'], said: '' },  // not flagged: raised nothing
] as unknown as Inspection[];
const names = { hands: 'hands', face: 'face', light: 'light and shadow' };

describe('Flaws in the side panel', () => {
  it('names the checkers that raised each flaw', () => {
    expect(flawsBy(['hands', 'face'], names, found)).toBe('hands (Counts), face (Counts, Vision)');
  });
  it('names a flaw set by hand alone, and one the list no longer has by its id', () => {
    expect(flawsBy(['light', 'anatomy', 'gone'], names, found)).toBe('light and shadow, anatomy, gone');
    expect(flawsBy([], names, found)).toBe('none');
  });
  it('is what the Flaws row shows where the image is at hand, and the plain names elsewhere', () => {
    const a = { id: 'flaws', module: 'core_inspection', type: 'choice', many: true, options: { choices: names } } as unknown as Attribute;
    expect(textOf(a, ['face'], { inspections: found } as never)).toBe('face (Counts, Vision)');
    expect(textOf(a, ['face', 'light'])).toBe('face, light and shadow');
  });
});
