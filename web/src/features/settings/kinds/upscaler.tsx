import { ComfySelect } from '../../../ui';
import type { KindDef } from '../kind';

const BEST = 'Best installed', PLAIN = 'Plain resize';

/** An upscale model: one of the engine's, the best one installed, or a plain resize. */
export const kind: KindDef = {
  id: 'upscaler', lists: () => 'upscalers', shown: (_p, v) => v === '-' ? PLAIN : v || BEST,
  Field: ({ p, save, off, listed }) => <ComfySelect value={String(p.value ?? '')} disabled={off} auto={BEST} aria-label={p.label}
    data={[{ value: '-', label: PLAIN }, ...listed.map(f => ({ value: f, label: f }))]} onChange={save} />,
};
