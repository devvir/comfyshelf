import { ComfySelect } from '../../../ui';
import { OWN, type KindDef } from '../kind';
import { ownable } from '../kinds';

const LISTS = { checkpoint: 'checkpoints', sampler: 'samplers', scheduler: 'schedulers' } as const;

/** One of the engine's own: a model, a sampler, a scheduler. */
export const kind: KindDef = {
  id: Object.keys(LISTS), own: true, lists: p => LISTS[p.kind as keyof typeof LISTS],
  Field: ({ p, save, off, listed, error }) => <ComfySelect value={String(p.value ?? '')} data={listed} auto={ownable(p) ? OWN : undefined}
    onChange={save} error={error} disabled={off} aria-label={p.label} />,
};
