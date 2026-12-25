// The Convert to video menu (prefs convert.menu.families): each model family and Custom, put in order by dragging, shown
// or not by its switch. Kept as their keys in order, with a - before one that is not shown.
import { useQuery } from '@tanstack/react-query';
import { SortHandle, Toggle, useSortable } from '../../../ui';
import { CUSTOM, arranged, familiesQuery } from '../../convert/menu';
import type { KindDef } from '../kind';
import s from './video_menu.module.css';

function Entries({ v, save, off }: { v: string[]; save: (v: string[]) => void; off: boolean }) {
  const { data } = useQuery(familiesQuery);
  const names: Record<string, string> = { ...Object.fromEntries((data ?? []).map(f => [f.key, f.label])), [CUSTOM]: 'Custom' };
  const all = arranged(v, [...(data ?? []).map(f => f.key), CUSTOM]);
  const keep = (x: typeof all) => save(x.map(e => (e.shown ? '' : '-') + e.key));
  const order = useSortable(all.map(e => e.key), ids => keep(ids.map(id => all.find(e => e.key === id)!)));
  if (!data) return null;
  return <div className={s.list}>
    {order.ids.map(id => { const e = all.find(x => x.key === id); return e && <div key={id} className={s.entry} {...order.row(id)}>
      {!off && <SortHandle {...order.handle(id, `Move ${names[id]}`)} />}
      <span className={s.name}>{names[id]}</span>
      <Toggle checked={e.shown} disabled={off} label={`Show ${names[id]}`} onChange={on => keep(all.map(x => x.key === id ? { ...x, shown: on } : x))} />
    </div>; })}
  </div>;
}

export const kind: KindDef = {
  id: 'video_menu', local: (_p, v) => v,
  shown: (_p, v) => (v as string[]).length ? (v as string[]).join(', ') : 'every family',
  Field: ({ v, save, off }) => <Entries v={v} save={save} off={off} />,
};
