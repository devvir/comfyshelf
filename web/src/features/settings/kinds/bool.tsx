import { Toggle } from '../../../ui';
import type { KindDef } from '../kind';

export const kind: KindDef = {
  id: 'bool', local: (_p, v) => v,
  Field: ({ p, v, setV, save, off }) => <Toggle checked={!!v} disabled={off} label={p.label} onChange={x => { setV(x); save(x); }} />,
};
