// The sidebar: the search, then each attribute's filter, in the order Settings gives them (app/attributes): its
// look is its type's, or its module's own (features/attributes). A filter about another kind of file than the one
// listed (Flaws while Videos is listed) is shown off, as it last was, and keeps what is picked in it: the server
// leaves it out (filtering.py), and it applies again when that kind is listed again.
import { useEffect, useMemo, useRef, useState } from 'react';
import { useDebouncedCallback } from '../../ui';
import { useFacets } from '../../api/queries';
import { filterQuery, useUi } from '../../store/ui';
import { TextField, toast } from '../../ui';
import { inSidebar, labelOf, useAttributes } from '../attributes/api';
import { FilterOf } from '../attributes/ui';
import { shownWord } from './shown';
import s from './Sidebar.module.css';

function Search() {
  const q = useUi(u => u.q), set = useUi(u => u.set);
  const [v, setV] = useState(q);
  useEffect(() => setV(q), [q]);
  const apply = useDebouncedCallback((x: string) => set({ q: x.trim() }), 300);
  return <TextField data-find="gallery" placeholder="Search name, prompt, path or #hash" value={v} onChange={x => { setV(x); apply(x); }} />;
}

export function Sidebar() {
  const u = useUi();
  const filters = useMemo(() => filterQuery(u), [u.f, u.q, u.p]);  // eslint-disable-line react-hooks/exhaustive-deps
  const { data: F } = useFacets(filters);
  const attrs = useAttributes();
  const kind = String(u.p.kind || 'images');
  const away = (a: { kinds?: string[] }) => !!a.kinds?.length && kind !== 'all' && !a.kinds.includes(kind);
  const last = useRef<Record<string, NonNullable<typeof F>['values'][string]>>({});  // each filter's values, as last listed where it applies

  // a picked value without images left (deleted, renamed elsewhere) would only give an empty gallery: drop it (not a
  // number's, which may be typed: a value or range nothing has is a fair question)
  useEffect(() => {
    if (!F) return;
    const pruned: string[] = [], f = { ...u.f };
    for (const [k, vals] of Object.entries(u.f)) {
      const facet = F.values[k], a = attrs?.find(x => x.key === k);
      if (!facet || a?.spans || (a && away(a))) continue;  // (one about another kind keeps what is picked: it is off, not empty)  // a number takes values and ranges as typed: an empty gallery is its answer
      const have = new Set(facet.items.flatMap((o: any) => [o, ...(o.children || [])]).map((o: any) => String(o.value).toLowerCase()));
      const keep = vals.filter(v => have.has(String(v).toLowerCase()));
      if (keep.length < vals.length) { pruned.push(labelOf(k)); if (keep.length) f[k] = keep; else delete f[k]; }
    }
    if (pruned.length) { u.set({ f }); toast(`The ${pruned.join(', ')} filter was cleared because no ${shownWord(u.p.kind)} match.`); }
  }, [F]);  // eslint-disable-line react-hooks/exhaustive-deps

  if (!F || !attrs) return <aside className={s.side}><Search /></aside>;  // the search needs nothing read: Ctrl+F finds it from the start
  for (const a of attrs) if (!away(a) && F.values[a.key]) last.current[a.key] = F.values[a.key];
  const filter = (a: (typeof attrs)[number]) => {
    if (!away(a)) return <FilterOf key={a.id} a={a} F={F} />;
    const was = { ...F, values: { ...F.values, ...(last.current[a.key] ? { [a.key]: last.current[a.key] } : {}) } };
    return <div key={a.id} className={s.away} inert title={`Only for ${a.kinds!.join(' and ')}`} data-away={a.key}><FilterOf a={a} F={was} /></div>;
  };
  return (
    <aside className={s.side} inert={u.like ? true : undefined} data-off={u.like ? '' : undefined} title={u.like ? 'Filters do not apply in Similar' : undefined}>
      <Search />
      {inSidebar(attrs).filter(a => !a.fixed || F.values[a.key]?.items.length).map(filter)}
    </aside>
  );
}
