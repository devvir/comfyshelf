import { describe, expect, it } from 'vitest';
import type { Card } from '../../api/types';
import { axisLabel, bucket, distinct, valueOf } from '../compare';
import { aliasParts, dur, num } from '../format';
import { stacks } from '../stack';
import { seedsOk, tidySeeds } from '../seeds';

const card = (p: Partial<Card>): Card => ({
  id: 1, v: '', thumb: '', file: '', path: '', width: 1, height: 1, model: 'm', model_alias: null, loras: [], seed: 1, steps: 8, cfg: 1,
  sampler: 's', scheduler: 'k', prompt_hash: 'abcdef0123', prompt_alias: null, has_meta: 1, parse_error: null, stars: 0, auto: null, auto_state: null, family: null, family_label: null, ...p,
});

describe('compare', () => {
  it('joins several fields into one value, sorted field by field (numbers as numbers)', () => {
    const items = [card({ cfg: 10, seed: 2 }), card({ cfg: 2, seed: 9 }), card({ cfg: 2, seed: 1 }), card({ cfg: 10, seed: 2 })];
    expect(valueOf(items[0], ['cfg', 'seed'])).toBe('10 · 2');
    expect(distinct(items, ['cfg', 'seed'])).toEqual(['2 · 1', '2 · 9', '10 · 2']);
    expect(axisLabel(['lora', 'cfg'])).toBe('LoRA + CFG');
  });
  it('similar prompts shown as one: a row by the group, a stack by each prompt', () => {
    const group = { hash: 'abcdef0123', alias: 'pier', prompts: 2 };
    const a = card({ id: 1, prompt_group: group }), b = card({ id: 2, prompt_hash: 'ffff000011', prompt_group: group });
    expect(valueOf(a, 'prompt')).toBe('#abcdef01 pier +1 similar');
    expect(valueOf(b, 'prompt')).toBe(valueOf(a, 'prompt'));
    expect(stacks([a, b], ['cfg']).length).toBe(2);  // the same seed and settings, two prompts: two pictures
    expect(stacks([a, b], ['prompt'])[0].layers).toEqual(['#abcdef01', '#ffff0000']);  // stacked by prompt: one card, a layer each
  });
  it('names models and LoRAs by their short names', () => {
    expect(valueOf(card({ model_alias: 'jugg', loras: [{ name: 'dmd2_x', alias: 'dmd2' }] }), ['model', 'lora'])).toBe('jugg · dmd2');
    expect(valueOf(card({ prompt_alias: 'cats/sofa' }), 'prompt')).toBe('#abcdef01 cats/sofa');
  });
  it('buckets each item once', () => {
    const m = bucket([1, 2, 3, 4], n => n % 2 ? 'odd' : 'even');
    expect([...m]).toEqual([['odd', [1, 3]], ['even', [2, 4]]]);
  });
});

describe('format', () => {
  it('shows settings and durations briefly', () => {
    expect(num(1.23456)).toBe('1.235'); expect(num(8)).toBe('8'); expect(num(null)).toBe('NA');
    expect(dur(45)).toBe('45 s'); expect(dur(600)).toBe('10 min'); expect(dur(3900)).toBe('1 h 05'); expect(dur(null)).toBe('?');
  });
  it('splits a category off an alias', () => {
    expect(aliasParts('outdoors/park')).toEqual(['outdoors/', 'park']); expect(aliasParts('park')).toEqual(['', 'park']);
  });
});

describe('seeds', () => {
  it('reads seeds and ranges as typed', () => {
    for (const ok of ['', '2-8', '2-8,100', ' 2 - 8 , 100,', '1,2,3']) expect(seedsOk(ok)).toBe(true);
    for (const bad of ['2-', 'a', '1-2-3', '-5']) expect(seedsOk(bad)).toBe(false);
    expect(tidySeeds(' 2 - 8 , 100,')).toBe('2-8,100');
  });
});
