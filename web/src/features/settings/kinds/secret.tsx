import { TextField } from '../../../ui';
import type { KindDef } from '../kind';

/** An account's key: never sent back to the page. A new one replaces it; the button beside it removes it. */
export const kind: KindDef = {
  id: 'secret', auto: { active: p => !!p.set, title: 'Remove the key' },
  Field: ({ p, v, setV, save, off, error }) => <TextField value={v} disabled={off} onChange={setV} error={error} aria-label={p.label}
    type="password" placeholder={p.set ? 'Saved' : undefined} onCommit={x => { if (String(x ?? '').trim()) save(x); }} />,
};
