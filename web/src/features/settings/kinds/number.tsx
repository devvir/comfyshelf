import { NumberField } from '../../../ui';
import { OWN, type KindDef } from '../kind';
import { ownable, shown } from '../kinds';

/** A number. One that may be left empty (each image's own) is saved as none when emptied. */
export const kind: KindDef = {
  id: ['int', 'float'], own: true, local: (p, v) => v == null ? '' : shown(p, v),
  Field: ({ p, v, setV, save, off, error }) => <NumberField kind={p.kind as 'int' | 'float'} value={v} disabled={off} min={p.min ?? undefined} max={p.max ?? undefined}
    onChange={setV} onCommit={x => save(ownable(p) && (x === '' || x == null) ? null : x)} error={error} aria-label={p.label} placeholder={ownable(p) ? OWN : undefined} />,
};
