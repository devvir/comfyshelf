import { TextField } from '../../../ui';
import type { KindDef } from '../kind';

/** A line of text: also the field of any kind without one of its own. */
export const kind: KindDef = {
  id: 'text',
  Field: ({ p, v, setV, save, off, error }) => <TextField value={v} disabled={off} onChange={setV} onCommit={save} error={error} aria-label={p.label} />,
};
