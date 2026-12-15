// A value in a short filter list (stars, auto enhance): picked like files (click, Ctrl, Shift).
import type { FacetItem } from '../../api/types';
import { count, exact, num } from '../../lib/format';
import { useUi } from '../../store/ui';
import { pick } from './selection';
import s from './FilterItems.module.css';

const useOn = (k: string, v: string | number) => useUi(u => (u.f[k] || []).includes(String(v)));

export function Chip({ k, o }: { k: string; o: FacetItem }) {
  const on = useOn(k, o.value);
  return <div className={s.chip} data-on={on || undefined} role="button" tabIndex={0} data-v={String(o.value)}
    onClick={e => pick(e, k, String(o.value))}
    onKeyDown={e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); pick(e, k, String(o.value)); } }}>
    {o.label || num(o.value)}<small title={exact(o.count)}>{count(o.count)}</small>
  </div>;
}
