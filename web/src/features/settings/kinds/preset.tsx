import { Dropdown } from '../../../ui';
import { pairs, type KindDef } from '../kind';

/** A preset sets every setting of its page; a change to one of them makes it Custom. */
export const kind: KindDef = {
  id: 'preset', auto: false,
  Field: ({ p, save }) => <Dropdown value={String(p.value ?? '')} auto="Custom" data={pairs(p).map(([value, l]) => ({ value, label: l }))}
    onChange={x => x && save(x)} aria-label={p.label} />,
};
