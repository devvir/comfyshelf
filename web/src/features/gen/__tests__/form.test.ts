// The New task form's rules: what a template fills in, what stays when the model or the workflow changes, and what
// comes along from elsewhere.
import { describe, expect, it } from 'vitest';
import type { GenTemplate } from '../../../api/types';
import { carry, filled, formFrom, lorasOut, sameLoras, type Form } from '../form';

const template = (over: Partial<GenTemplate> = {}): GenTemplate => ({
  family: 'sdxl', resizable: true, seedable: true, size: [896, 1152],
  prompt: { kind: 'text', editable: true, negative_used: true, positive: 'a cafe', g: 'a cafe', l: 'a cafe', negative: 'blurry', hash: 'h' },
  settings: [{ key: 'steps', label: 'Steps', type: 'int', value: 8 }, { key: 'sampler', label: 'Sampler', type: 'select', value: 'lcm', options: ['lcm', 'euler'] }],
  loras: [{ name: 'dmd2.safetensors', strength: 1, clip: null }],
  ...over,
} as GenTemplate);
const seeds = { mode: 'random' as const, count: 10, spec: '1-100' };

describe('the New task form', () => {
  it('starts as the template has it', () => {
    const f = formFrom(template(), seeds);
    expect(f.settings).toEqual({ steps: 8, sampler: 'lcm' });
    expect(f.loras).toEqual([{ name: 'dmd2.safetensors', strength: 1, clip: null }]);
    expect(f.lorasMode).toBe('own');
  });

  it('keeps what was changed by hand when another workflow arrives, and takes the rest from it', () => {
    const was: Form = { ...formFrom(template(), seeds), settings: { steps: 30, sampler: 'euler' }, size: [512, 512],
      loras: [{ name: 'mine.safetensors', strength: 0.7, clip: 0.5 }] };
    const next = template({ family: 'flux', size: [1024, 1024], loras: [],
      settings: [{ key: 'steps', label: 'Steps', type: 'int', value: 20 }, { key: 'sampler', label: 'Sampler', type: 'select', value: 'euler', options: ['euler'] }] } as Partial<GenTemplate>);
    const untouched = carry(next, was, 'sdxl', true, new Set());
    expect(untouched.settings).toEqual({ steps: 20, sampler: 'euler' });  // another family: its own
    expect(untouched.size).toEqual([1024, 1024]);
    expect(untouched.loras).toEqual([]);
    const touched = carry(next, was, 'sdxl', true, new Set(['set:steps', 'size', 'loras']));
    expect(touched.settings.steps).toBe(30);
    expect(touched.size).toEqual([512, 512]);
    expect(touched.loras).toEqual([]);  // even LoRAs chosen by hand: an SDXL LoRA does nothing on Flux
    const kin = carry(template({ family: 'sdxl', size: [1024, 1024], loras: [] }), was, 'sdxl', true, new Set(['loras']));
    expect(kin.loras).toEqual(was.loras);  // the same family: kept
  });

  it('keeps the settings for another model of the same family, but not a choice the new workflow lacks', () => {
    const was: Form = { ...formFrom(template(), seeds), settings: { steps: 12, sampler: 'lcm' } };
    const next = template({ settings: [{ key: 'steps', label: 'Steps', type: 'int', value: 20 }, { key: 'sampler', label: 'Sampler', type: 'select', value: 'euler', options: ['euler'] }] } as Partial<GenTemplate>);
    expect(carry(next, was, 'sdxl', true, new Set()).settings).toEqual({ steps: 12, sampler: 'euler' });
  });

  it('keeps each part\'s prompt when the workflow is built again with more parts (its prompts under new keys)', () => {
    const part = (k: number, node: number) => ({ key: `text:${node}:text`, label: 'Prompt', type: 'text', value: `part ${k}`, prompt: `Part ${k} prompt`, role: 'positive' });
    const four = template({ settings: [part(2, 10), part(3, 11), part(4, 12)] } as Partial<GenTemplate>);
    const six = template({ settings: [part(2, 20), part(3, 21), part(4, 22), part(5, 23), part(6, 24)] } as Partial<GenTemplate>);
    const touched = new Set(['set:text:10:text', 'set:text:12:text']);
    const was: Form = { ...formFrom(four, seeds), settings: { 'text:10:text': 'she waves', 'text:11:text': 'part 3', 'text:12:text': 'she runs' } };
    const f = carry(six, was, 'sdxl', false, touched, four);
    expect(f.settings).toEqual({ 'text:20:text': 'she waves', 'text:21:text': 'part 3', 'text:22:text': 'she runs', 'text:23:text': 'part 5', 'text:24:text': 'part 6' });
    expect(touched.has('set:text:20:text') && touched.has('set:text:22:text') && !touched.has('set:text:21:text')).toBe(true);  // still yours: sent
  });

  it('takes what came along only where the workflow has a place for it', () => {
    const t = template({ resizable: false } as Partial<GenTemplate>), touched = new Set<string>();
    const f = filled(t, formFrom(t, seeds), { positive: 'a park', settings: { steps: 25, sampler: 'unknown', cfg: 7 }, size: [640, 640], seed: 42 }, touched);
    expect(f.prompt.positive).toBe('a park');
    expect(f.settings).toEqual({ steps: 25, sampler: 'lcm' });  // a sampler this workflow does not offer is left; cfg has no place
    expect(f.size).toEqual([896, 1152]);
    expect(f.seeds).toEqual({ mode: 'list', count: 1, spec: '42' });
    expect([...touched]).toEqual(['set:steps']);
  });

  it('sends LoRAs without unfinished rows, and a clip strength only where the workflow has one', () => {
    const ls = [{ name: 'a', strength: 1, clip: 0.5 }, { name: '', strength: 1, clip: 1 }];
    expect(lorasOut(ls, true)).toEqual([{ name: 'a', strength: 1, clip: 0.5 }]);
    expect(lorasOut(ls, false)).toEqual([{ name: 'a', strength: 1, clip: null }]);
    expect(sameLoras([{ name: 'a', strength: 1, clip: null }], [{ name: 'a', strength: 1, clip: null }])).toBe(true);
    expect(sameLoras([{ name: 'a', strength: 0.9, clip: null }], [{ name: 'a', strength: 1, clip: null }])).toBe(false);
  });
});

describe('promptChanged', () => {
  const seeds = { mode: 'same' as const, spec: '', count: 1 };
  it('is false for the source prompt, true once its text or a used negative differs', async () => {
    const { promptChanged } = await import('../form');
    const t = template(), f = formFrom(t, seeds as never);
    expect(promptChanged(t, f, t)).toBe(false);
    expect(promptChanged(t, { ...f, prompt: { ...f.prompt, positive: 'a bar' } }, t)).toBe(true);
    expect(promptChanged(t, { ...f, prompt: { ...f.prompt, negative: 'sharp' } }, t)).toBe(true);
    const fixed = template({ prompt: { ...t.prompt, editable: false } });
    expect(promptChanged(fixed, { ...f, prompt: { ...f.prompt, positive: 'a bar' } }, t)).toBe(false);  // a prompt that cannot be edited
  });
});
