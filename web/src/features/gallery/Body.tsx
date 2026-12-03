// The gallery's images: a grid, groups by a field, or the compare table (X values as rows, Y as columns).
import { memo, useMemo } from 'react';
import type { Card as CardT } from '../../api/types';
import { axisLabel, bucket, cellKey, distinct, valueOf } from '../../lib/compare';
import { useSession } from '../../store/session';
import { Card } from './Card';
import s from './Body.module.css';

type Index = Map<CardT, number>;

function Cards({ items, index }: { items: CardT[]; index: Index }) {
  const current = useSession(x => x.current), picked = useSession(x => x.picked);
  return <>{items.map(it => <Card key={it.id} it={it} i={index.get(it)!} current={it.id === current} picked={picked.has(it.id)} />)}</>;
}

const Grid = ({ items, index }: { items: CardT[]; index: Index }) => <div className={s.grid}><Cards items={items} index={index} /></div>;

function Groups({ items, a, index }: { items: CardT[]; a: string | string[]; index: Index }) {
  const by = bucket(items, i => valueOf(i, a));
  return <>{distinct(items, a).map(v => <section key={v}>
    <div className={s.group}>{axisLabel(a)} {v} <small>{by.get(v)!.length}</small></div>
    <Grid items={by.get(v)!} index={index} />
  </section>)}</>;
}

function Matrix({ items, x, y, index }: { items: CardT[]; x: string[]; y: string[]; index: Index }) {
  const R = distinct(items, x), C = distinct(items, y), by = bucket(items, i => cellKey(i, x, y));
  return <table className={s.matrix}>
    <thead><tr><th>{axisLabel(x)} \ {axisLabel(y)}</th>{C.map(c => <th key={c}>{c}</th>)}</tr></thead>
    <tbody>{R.map(r => <tr key={r}><th className={s.r}>{r}</th>{C.map(c =>
      <td key={c}><div className={s.cell}><Cards items={by.get(r + '\u0000' + c) || []} index={index} /></div></td>)}</tr>)}</tbody>
  </table>;
}

export const Body = memo(function Body({ items, mode, group, x, y }: { items: CardT[]; mode: string; group: string; x: string[]; y: string[] }) {
  const index = useMemo(() => new Map(items.map((it, i) => [it, i])), [items]);
  if (mode === 'compare') return y.length ? <Matrix items={items} x={x} y={y} index={index} /> : <Groups items={items} a={x} index={index} />;
  return group ? <Groups items={items} a={group} index={index} /> : <Grid items={items} index={index} />;
});
