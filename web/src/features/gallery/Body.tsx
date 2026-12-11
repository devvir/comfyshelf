// The gallery's images: a grid, groups by a field, or the compare table (X values as rows, Y as columns). With Z
// fields picked, variations of one picture stack into one card (Stack.tsx).
import { Fragment, memo, useMemo, useRef } from 'react';
import type { Card as CardT } from '../../api/types';
import { axisLabel, bucket, cellKey, distinct, valueOf } from '../../lib/compare';
import { layersOf, stacks } from '../../lib/stack';
import { useSession } from '../../store/session';
import { useUi } from '../../store/ui';
import { useFlip, usePhone } from '../../ui';
import { Card } from './Card';
import { Stack } from './Stack';
import { useGalleryPage } from './useGallery';
import s from './Body.module.css';

type Index = Map<CardT, number>;

type Within = (string | string[])[];

/** within: the fields that placed these cards (a group's, the Matrix's axes): a pinned stack keeps to their values. */
function Cards({ items, index, except, within }: { items: CardT[]; index: Index; except?: string[]; within?: Within }) {
  const stacked = useUi(u => u.z.length > 0);
  return stacked ? <Stacks items={items} index={index} except={except} within={within} /> : <Plain items={items} index={index} />;
}

function Plain({ items, index }: { items: CardT[]; index: Index }) {
  const current = useSession(x => x.current), picked = useSession(x => x.picked);
  return <>{items.map(it => <Card key={it.id} it={it} i={index.get(it)!} current={it.id === current} picked={picked.has(it.id)} />)}</>;
}

const NONE: string[] = [], EMPTY: CardT[] = [];
/** Variations of one picture as one card. The layers are the whole page's, so every stack reads the same layer; they
 * are worked out once for the page (lib/stack.ts keeps the last answer), and a cell's stacks once per page too. */
function Stacks({ items, index, except = NONE, within = NONE }: { items: CardT[]; index: Index; except?: string[]; within?: Within }) {
  const z = useUi(u => u.z), layer = useUi(u => u.layer), all = useGalleryPage(p => p.items);
  const layers = layersOf(all, z);
  const list = useMemo(() => stacks(items, z, except), [items, z, except]);
  return <>{list.map(st => <Stack key={st.key} st={st} layers={layers} layer={layer && layers.includes(layer) ? layer : null} index={index} except={except} within={within} />)}</>;
}

function Grid({ items, index, within }: { items: CardT[]; index: Index; within?: Within }) {
  const stacked = useUi(u => u.z.length > 0);
  return <div className={s.grid} data-stacks={stacked || undefined}><Cards items={items} index={index} within={within} /></div>;
}

/** The rows' values: in the server's order when it ranked them (each card says its row), else by value. */
const rowsOf = (items: CardT[], a: string | string[]) => items.length && items[0].row != null ? [...new Set(items.map(i => valueOf(i, a)))] : distinct(items, a);

function Groups({ items, a, index }: { items: CardT[]; a: string | string[]; index: Index }) {
  const by = bucket(items, i => valueOf(i, a)), within = useMemo(() => [a], [a]);
  const box = useRef<HTMLDivElement>(null);
  useFlip(box);  // a group that changes place (a new image puts it first) slides there
  return <div ref={box}>{rowsOf(items, a).map(v => <section key={v} data-flip={v}>
    <div className={s.group} data-group={v}>{axisLabel(a)} {v} <small>{by.get(v)!.length}</small></div>
    <Grid items={by.get(v)!} index={index} within={within} />
  </section>)}</div>;
}

function Matrix({ items, x, y, index }: { items: CardT[]; x: string[]; y: string[]; index: Index }) {
  const R = rowsOf(items, x), C = distinct(items, y), by = bucket(items, i => cellKey(i, x, y));
  const except = useMemo(() => [...x, ...y], [x, y]), within = useMemo(() => [x, y], [x, y]);
  const phone = usePhone();  // no room for a column of row names: each row's name on a line above it
  const box = useRef<HTMLTableElement>(null);
  useFlip(box);  // a row that changes place (a new image puts it first) slides there
  const cells = (r: string) => C.map(c =>
    <td key={c}><div className={s.cell}><Cards items={by.get(r + '\u0000' + c) || EMPTY} index={index} except={except} within={within} /></div></td>);
  return <table ref={box} className={s.matrix} data-phone={phone || undefined}>
    <thead><tr>{!phone && <th>{axisLabel(x)} \ {axisLabel(y)}</th>}{C.map(c => <th key={c}>{c}</th>)}</tr></thead>
    <tbody>{R.map(r => phone
      ? <Fragment key={r}><tr className={s.named} data-flip={r + '\u0000name'}><th colSpan={C.length}><span>{r}</span></th></tr><tr data-flip={r}>{cells(r)}</tr></Fragment>
      : <tr key={r} data-flip={r}><th className={s.r}>{r}</th>{cells(r)}</tr>)}</tbody>
  </table>;
}

export const Body = memo(function Body({ items, mode, group, x, y }: { items: CardT[]; mode: string; group: string; x: string[]; y: string[] }) {
  const index = useMemo(() => new Map(items.map((it, i) => [it, i])), [items]);
  if (mode === 'compare') return y.length ? <Matrix items={items} x={x} y={y} index={index} /> : <Groups items={items} a={x} index={index} />;
  return group ? <Groups items={items} a={group} index={index} /> : <Grid items={items} index={index} />;
});
