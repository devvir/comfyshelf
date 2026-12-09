import type { PrefLora } from '../../../api/types';
import { shortName } from '../../../lib/format';
import { LoraList } from '../../../ui';
import type { KindDef } from '../kind';

export const kind: KindDef = {
  id: 'loras', lists: () => 'loras', local: (_p, v) => v,
  shown: (_p, v) => (v as PrefLora[]).map(l => `${shortName(l.name)} ×${l.strength}`).join(', ') || 'none',
  Field: ({ v, setV, save, off, listed }) => <LoraList value={v} names={listed} disabled={off} onChange={setV}
    onCommit={x => { setV(x); if (x.every(l => l.name)) save(x); }} />,
};
