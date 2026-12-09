import { Dropdown } from '../../../ui';
import type { KindDef } from '../kind';

/** One of a few numbers, each shown as a scale (2×). */
export const kind: KindDef = {
  id: 'select',
  Field: ({ p, v, save, off }) => <Dropdown value={String(v)} disabled={off} data={p.options.map(o => ({ value: String(o), label: `${o}×` }))}
    onChange={x => save(Number(x))} aria-label={p.label} />,
};
