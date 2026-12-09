import { ChipGroup } from '../../../ui';
import { labelOf, pairs, type KindDef } from '../kind';

/** Any of a few choices. */
export const kind: KindDef = {
  id: 'checks', local: (_p, v) => v, shown: (p, v) => (v as string[]).map(x => labelOf(p, x)).join(', ') || 'none',
  Field: ({ p, save, off }) => <ChipGroup disabled={off} options={pairs(p)} value={p.value as string[]} onChange={save} label={p.label} />,
};
