// A date: today, the last 7 or 30 days, or any two days (its filter's narrowing value: 'YYYY-MM-DD..YYYY-MM-DD').
import { setParam, useParam } from '../../../store/ui';
import s from '../../gallery/Sidebar.module.css';
import type { FilterProps, TypeUI } from '../ui';

const day = (d: Date) => d.toISOString().slice(0, 10);
const ago = (n: number) => { const d = new Date(); d.setDate(d.getDate() - n); return day(d); };

function Days({ a }: FilterProps) {
  const name = a.params[0]?.name ?? a.key, made = useParam(name);
  const [lo, hi] = made ? made.split('..') : ['', ''];
  const set = (x: string, y: string) => setParam(name, x && y ? `${x}..${y}` : '');
  const quick: [string, string][] = [['today', ago(0)], ['7 days', ago(6)], ['30 days', ago(29)]];
  return <section>
    <h3 className={s.h}>{a.label}<span className={s.sp} />{made && <button className={s.clear} onClick={() => set('', '')}>clear</button>}</h3>
    <div className={s.chips}>
      {quick.map(([l, from]) => <button key={l} className={s.metaChip} data-on={lo === from && hi === ago(0) || undefined} onClick={() => set(from, ago(0))}>{l}</button>)}
    </div>
    <div className={s.dates}>
      <input type="date" className={s.date} aria-label={`${a.label} from`} value={lo} max={hi || undefined} onChange={e => set(e.currentTarget.value, hi || e.currentTarget.value)} />
      <span className="muted">–</span>
      <input type="date" className={s.date} aria-label={`${a.label} to`} value={hi} min={lo || undefined} onChange={e => set(lo || e.currentTarget.value, e.currentTarget.value)} />
    </div>
  </section>;
}

export const ui: TypeUI = { type: 'date', Filter: Days };
