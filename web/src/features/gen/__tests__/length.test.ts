// A video's length: which way it is made, in how many parts, and what the parts' prompts start as.
import { describe, expect, it } from 'vitest';
import type { GenTemplate } from '../../../api/types';
import type { Form } from '../form';
import { firstPart, inParts, lengthened, partsFor, secondsOf, wayFor, workflowFor } from '../length';

const WAN = { value: 4, default: 4, min: 1, max: 24, first: 81, step: 76, fps: 16, written: false };
const L = { way: 'one_go' as const, one_go: 'template:a', parts: 'template:b', most: 5, in_parts: WAN };

describe('the length of a video', () => {
  it('takes one go as long as that is good for, then as many parts as it needs', () => {
    expect([5, 5.5, 12, 60].map(s => workflowFor(L, wayFor(L, s, null), s))).toEqual(['template:a', 'template:b?parts=2', 'template:b?parts=3', 'template:b?parts=13']);
    expect(wayFor(L, 8, 'one_go')).toBe('one_go');  // picked by hand
    for (let n = 1; n <= 24; n++) expect(partsFor(WAN, Math.round(secondsOf(WAN, n) * 10) / 10)).toBe(n);  // what is shown, typed again, is the same video
    expect(partsFor(WAN, 9999)).toBe(24);
  });

  it('writes a prompt in parts from one that is not, and back', () => {
    expect(inParts('a dog runs', 3)).toBe('#1 a dog runs\n\n#2 a dog runs\n\n#3 a dog runs');
    expect(inParts('#1 a dog runs\n\n#2 it stops', 3)).toBe('#1 a dog runs\n\n#2 it stops\n\n#3 it stops');
    expect(inParts('#1 a\n\n#2 b\n\n#3 c', 2)).toBe('#1 a\n\n#2 b\n\n#3 c');  // nothing written is cut
    expect([firstPart('#1 a dog runs\n\n#2 it stops'), firstPart('a dog runs')]).toEqual(['a dog runs', 'a dog runs']);
  });

  it('fills the parts nobody wrote with the video\'s own words, and leaves the others', () => {
    const part = (k: number) => ({ key: `text:${k}`, label: 'Prompt', type: 'text', role: 'positive', prompt: `Part ${k} prompt`, value: 'She stands up' });
    const t = { length: { ...L, way: 'parts' }, parts: WAN, settings: [part(2), part(3)] } as unknown as GenTemplate;
    const f = { prompt: { positive: 'a dog runs', g: '', l: '', negative: '' }, settings: { 'text:2': 'it jumps', 'text:3': 'She stands up' } } as unknown as Form;
    const touched = new Set(['set:text:2']), filled = new Set<string>();
    const out = lengthened(t, f, touched, filled);
    expect(out.settings).toEqual({ 'text:2': 'it jumps', 'text:3': 'a dog runs' });
    expect([touched.has('set:text:3'), [...filled]]).toEqual([true, ['Part 3 prompt']]);
  });
});
