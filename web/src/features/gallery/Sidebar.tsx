// The sidebar: the search, then each attribute's filter, in the order Settings gives them (app/attributes): its
// look is its type's, or its module's own (features/attributes).
import { useEffect, useMemo, useState } from 'react';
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
  return <TextField data-find="gallery" placeholder="Search prompt, path or #hash" value={v} onChange={x => { setV(x); apply(x); }} />;
}

export function Sidebar() {
  const u = useUi();
  const filters = useMemo(() => filterQuery(u), [u.f, u.q, u.p]);  // eslint-disable-line react-hooks/exhaustive-deps
  const { data: F } = useFacets(filters);
  const attrs = useAttributes();

  // a picked value without images left (deleted, renamed elsewhere) would only give an empty gallery: drop it (not a
  // number's, which may be typed: a value or range nothing has is a fair question)
  useEffect(() => {
    if (!F) return;
    const pruned: string[] = [], f = { ...u.f };
    for (const [k, vals] of Object.entries(u.f)) {
      const facet = F.values[k];
      if (!facet || attrs?.find(a => a.key === k)?.spans) continue;  // a number takes values and ranges as typed: an empty gallery is its answer
      const have = new Set(facet.items.flatMap((o: any) => [o, ...(o.children || [])]).map((o: any) => String(o.value).toLowerCase()));
      const keep = vals.filter(v => have.has(String(v).toLowerCase()));
      if (keep.length < vals.length) { pruned.push(labelOf(k)); if (keep.length) f[k] = keep; else delete f[k]; }
    }
    if (pruned.length) { u.set({ f }); toast(`The ${pruned.join(', ')} filter was cleared because no ${shownWord(u.p.kind)} match.`); }
  }, [F]);  // eslint-disable-line react-hooks/exhaustive-deps

  if (!F || !attrs) return <aside className={s.side} />;
  return (
    <aside className={s.side} inert={u.like ? true : undefined} data-off={u.like ? '' : undefined} title={u.like ? 'Filters do not apply in Similar' : undefined}>
      <Search />
      {inSidebar(attrs).filter(a => !a.fixed || F.values[a.key]?.items.length).map(a => <FilterOf key={a.id} a={a} F={F} />)}
    </aside>
  );
}
