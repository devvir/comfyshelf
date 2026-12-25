import { expect, it } from 'vitest';
import { plainNames } from '../molecules/Pickers';

it('files read by their names; two of one name say their folders', () => {
  const data = [{ group: 'MiniMax H3', items: [{ value: 'fast.safetensors', label: 'fast' }, { value: 'MiniMax H3/fast.safetensors', label: 'fast' }, { value: 'P-H3/base.safetensors', label: 'base' }] }];
  expect((plainNames(data as any) as any)[0].items.map((x: any) => x.label)).toEqual(['fast (no folder)', 'fast (MiniMax H3)', 'base']);
  expect((plainNames(['a.safetensors', 'b.gguf', 'euler', 'a.safetensors']) as any).map((x: any) => x.label)).toEqual(['a.safetensors', 'b', 'euler', 'a.safetensors']);
});
