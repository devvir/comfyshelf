// A choice: a short list of chips. Picked values (click, Ctrl, Shift, as files), each with its image count; or,
// for an attribute whose filter reads one value instead (picks: false), one of its choices.
import { setParam, useParam } from '../../../store/ui';
import { Chip } from '../FilterItems';
import { clearSel } from '../selection';
import s from '../Filters.module.css';
import { Choices, Dropdown, FilterHead } from '../../../ui';
import { useUi } from '../../../store/ui';
import { useMatch } from './text';
import type { EditorProps, FilterProps, TypeUI } from '../ui';

export function Chips({ a, facet, head }: FilterProps & { head?: React.ReactNode }) {
  const picked = useUi(u => u.f[a.key]?.length ?? 0);
  return <section>
    <FilterHead className={s.top} label={a.label} after={head} onClear={picked ? () => clearSel(a.key) : undefined} {...useMatch(a)} />
    <div className={s.chips} data-list={a.key}>
      {facet.items.length ? facet.items.map(o => <Chip key={String(o.value)} k={a.key} o={o} />) : <small className="muted">nothing yet</small>}
    </div>
  </section>;
}

function OneOf({ a }: FilterProps) {
  const name = a.params[0]?.name ?? a.key, choices = (a.options.choices ?? {}) as Record<string, string>;
  const now = useParam(name, String(a.options.default ?? ''));
  return <section>
    <h3 className={s.h}>{a.label}</h3>
    <div className={s.chips}>{Object.entries(choices).map(([v, l]) =>
      <button key={v} className={s.metaChip} data-on={now === v || undefined} onClick={() => setParam(name, v)}>{l}</button>)}</div>
  </section>;
}

function Choice(p: FilterProps) {
  if (!p.a.picks) return <OneOf {...p} />;
  return p.facet.items.length ? <Chips {...p} /> : null;  // until something has one of its values
}

const namesOf = (a: FilterProps['a']) => (a.options.choices ?? {}) as Record<string, string>;

// One of its choices, or, for an attribute an image has several of (Flaws), any of them. Either can be emptied.
function Pick({ a, value, onChange, size, placeholder, className }: EditorProps) {
  const data = Object.entries(namesOf(a)).map(([v, l]) => ({ value: v, label: l }));
  if (a.many) {
    const list = Array.isArray(value) ? value.map(String) : value == null || value === '' ? [] : String(value).split(',').filter(Boolean);
    return <Choices size={size} className={className} placeholder={placeholder} aria-label={a.label} value={list} onChange={onChange} data={data} />;
  }
  return <Dropdown clearable size={size} className={className} placeholder={placeholder} aria-label={a.label} value={value == null || value === '' ? null : String(value)} onChange={onChange} data={data} />;
}

const text = (v: unknown, a: FilterProps['a']) => {
  const names = namesOf(a), list = (Array.isArray(v) ? v : v == null || v === '' ? [] : [v]).map(x => names[String(x)] ?? String(x));
  return list.join(', ') || 'none';
};

export const ui: TypeUI = { type: 'choice', Filter: Choice, Editor: Pick, text };
