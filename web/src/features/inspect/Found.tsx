// What each checker found in an image, for the side panel: its verdict, the flaws, and what it said.
import type { Inspection } from '../../api/types';
import { Hint, TextBlock } from '../../ui';
import { known } from '../attributes/api';
import s from './Inspect.module.css';

export const flawName = (id: string) => ((known().find(a => a.id === 'flaws')?.options as { choices?: Record<string, string> } | undefined)?.choices?.[id]) ?? id;

function verdict(r: Inspection) {
  if (r.verdict === 'flagged') return `Flawed: ${r.flaws.map(flawName).join(', ') || 'other'}`;
  return r.verdict === 'clean' ? 'No flaws found' : r.verdict === 'failed' ? 'Could not look' : 'Did not look';  // failed: why, below; it runs again next time
}

export function Found({ found }: { found: Inspection[] }) {
  return <div className={s.found}>{found.map(r => <div key={r.checker} data-checker={r.checker}>
    <h5>{r.label} · {verdict(r)}</h5>
    {r.said ? <TextBlock maxHeight="30vh">{r.said}</TextBlock> : <Hint>Nothing said.</Hint>}
  </div>)}</div>;
}
