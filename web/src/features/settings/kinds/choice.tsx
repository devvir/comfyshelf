import { Dropdown } from '../../../ui';
import { labelOf, pairs, type KindDef } from '../kind';

export const kind: KindDef = {
  id: 'choice', shown: labelOf,
  Field: ({ p, save, off }) => <Dropdown value={String(p.value ?? '')} disabled={off} aria-label={p.label}
    data={pairs(p).filter(o => o[0]).map(([value, l]) => ({ value, label: l }))} auto={pairs(p).find(o => !o[0])?.[1]} onChange={save} />,
};
