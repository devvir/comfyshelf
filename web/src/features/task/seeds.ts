// The seeds a task window starts with, from Settings (New task: how many random seeds, which range), so every
// window that offers New task's seed choice starts from the same place. count: a window's own number of random
// seeds (one extension, say), instead of the setting's.
import { usePref } from '../../api/queries';
import type { Seeds } from '../../ui';

/** The ceiling of random seeds, as ComfyUI's page randomizes (the server's is generate.SEED_MAX). */
export const SEED_MAX = 2 ** 50;
export const randomSeed = () => Math.floor(Math.random() * SEED_MAX);

export function useSeedDefaults(count?: number): Seeds {
  const random = usePref<number>('new_task.seeds.random_count') ?? 10, range = usePref<string>('new_task.seeds.range') ?? '1-100';
  return { mode: 'random', count: count ?? random, spec: range };
}
