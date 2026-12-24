// The gallery's images: a grid, groups by a field, or the compare table (X values as rows, Y as columns). With Z
// fields picked, variations of one picture stack into one card (Stack.tsx). Sorted Custom, the rows (and the
// table's columns) are put in order by dragging their names; the order is kept on this device, per arrangement.
import { Fragment, memo, useEffect, useMemo, useRef, useState } from 'react';
import type { Card as CardT } from '../../api/types';
import { EXACT_PROMPT, axisLabel, bucket, cellKey, distinct, fieldValue, valueOf } from '../../lib/compare';
import { layersOf, stacks } from '../../lib/stack';
import { useSession } from '../../store/session';
import { ui, useUi } from '../../store/ui';
import { Near, SortHandle, Tip, useFlip, usePhone, useSortable } from '../../ui';
import { Card, CardShell } from './Card';
import { Stack } from './Stack';
import { CUSTOM, MAX_PLACED, useGalleryPage } from './useGallery';
import s from './Body.module.css';

type Index = Map<CardT, number>;

type Within = (string | string[])[];

/** within: the fields that placed these cards (a group's, the Matrix's axes): a pinned stack keeps to their values. */
function Cards({ items, index, except, within }: { items: CardT[]; index: Index; except?: string[]; within?: Within }) {
  const stacked = useUi(u => u.z.length > 0);
  return stacked ? <Stacks items={items} index={index} except={except} within={within} /> : <Plain items={items} index={index} />;
}

/** Each card is drawn only near the screen (ui/Near); the current one always, so the keyboard keeps its place. */
function Plain({ items, index }: { items: CardT[]; index: Index }) {
  const current = useSession(x => x.current), picked = useSession(x => x.picked);
  return <>{items.map(it => {
    const i = index.get(it)!, on = picked.has(it.id), here = it.id === current;
    return <Near key={it.id} id={`card:${it.id}`} className={s.slot} keep={here} away={<CardShell it={it} i={i} picked={on} />}>
      {() => <Card it={it} i={i} current={here} picked={on} />}</Near>;
  })}</>;
}

const NONE: string[] = [], EMPTY: CardT[] = [];
/** Variations of one picture as one card. The layers are the whole page's, so every stack reads the same layer; they
 * are worked out once for the page (lib/stack.ts keeps the last answer), and a cell's stacks once per page too. */
function Stacks({ items, index, except = NONE, within = NONE }: { items: CardT[]; index: Index; except?: string[]; within?: Within }) {
  const z = useUi(u => u.z), layer = useUi(u => u.layer), all = useGalleryPage(p => p.items);
  const layers = layersOf(all, z);
  const list = useMemo(() => stacks(items, z, except), [items, z, except]);
  const current = useSession(x => x.current), picked = useSession(x => x.picked);
  return <>{list.map(st => {
    const top = st.cards[0], here = st.cards.some(c => c.id === current);
    const away = <div className={s.pile} data-cell={st.cards.map(c => index.get(c)).join()}><CardShell it={top} i={index.get(top)!} picked={picked.has(top.id)} /></div>;
    return <Near key={st.key} id={`stack:${st.key}`} className={s.slot} keep={here} away={away}>
      {() => <Stack st={st} layers={layers} layer={layer && layers.includes(layer) ? layer : null} index={index} except={except} within={within} />}</Near>;
  })}</>;
}

function Grid({ items, index, within }: { items: CardT[]; index: Index; within?: Within }) {
  const stacked = useUi(u => u.z.length > 0);
  return <div className={s.grid} data-stacks={stacked || undefined}><Cards items={items} index={index} within={within} /></div>;
}

/** A row's name: each field on a line of its own, and each LoRA too. There is room across, beside a row of images,
 * and none to waste on wrapping. */
const nameLines = (it: CardT, a: string | string[]) => (Array.isArray(a) ? a : [a]).flatMap(f => {
  if ((f === 'lora' || f === 'lora_strength') && it.loras.length) return fieldValue(it, f).split(' + ');
  if (f === 'prompt' || f === EXACT_PROMPT) {  // the hash, then the prompt's name (and how many like it) under it
    const g = f === 'prompt' ? it.prompt_group : null, hash = g ? g.hash : it.prompt_hash, alias = g ? g.alias : it.prompt_alias;
    return hash ? [`#${hash.slice(0, 8)}`, ...(alias ? [alias] : []), ...(g ? [`+${g.prompts - 1} similar`] : [])] : ['no prompt'];
  }
  return [fieldValue(it, f)];
});

function RowName({ it, a }: { it: CardT; a: string | string[] }) {
  return <span className={s.lines}>{nameLines(it, a).map((l, i) => <span key={i}>{l}</span>)}</span>;
}

/** A row's fields, one line each, as the folded strip shows them: a prompt by its hash, LoRAs together. */
const shortParts = (it: CardT, a: string | string[]) => [a].flat().map(f => f === 'prompt' || f === EXACT_PROMPT ? nameLines(it, f)[0] : fieldValue(it, f));

/** px: the row names folded to a strip, a line for each of its fields (three at most) */
const narrow = (fields: number) => 10 + 16 * fields;

/** Scrolled sideways far enough that the first column of images reaches the folded strip: the row names fold to it,
 *  and unfold when scrolled back. Nothing is laid out again: the column keeps its width, and only what covers the
 *  images changes. */
function useFolded(table: React.RefObject<HTMLTableElement | null>, on: boolean, width: number) {
  const [folded, setFolded] = useState(false);
  useEffect(() => {
    const t = table.current, view = t?.closest<HTMLElement>('[data-scroll]') ?? t?.parentElement;
    if (!t || !view || !on) { setFolded(false); return; }
    let frame = 0;
    const look = () => {
      frame = 0;
      const first = t.querySelector<HTMLElement>('tbody td');
      if (first) setFolded(first.getBoundingClientRect().left - view.getBoundingClientRect().left <= width);
    };
    const onScroll = () => { if (!frame) frame = requestAnimationFrame(look); };
    view.addEventListener('scroll', onScroll, { passive: true });
    look();
    return () => { view.removeEventListener('scroll', onScroll); cancelAnimationFrame(frame); };
  }, [table, on, width]);
  return folded;
}

const sorted = (u: { sort: string; like: unknown }) => u.sort === CUSTOM && !u.like;

/** The rows' order dragged by hand (Custom): what is kept is every row placed so far, in order. This page holds a
 * run of the rows as the server ranked them, so the new order replaces that run, and rows placed on other pages
 * stay before or after it. */
function useRowOrder(key: string, rowIds: string[]) {
  return useSortable(rowIds, ids => {
    const s = ui(), list = s.rowOrder[key] ?? [], here = new Set(rowIds);
    const first = list.findIndex(id => here.has(id));
    const before = (first < 0 ? list : list.slice(0, first)).filter(id => !here.has(id));
    const after = first < 0 ? [] : list.slice(first).filter(id => !here.has(id));
    s.set({ rowOrder: { ...s.rowOrder, [key]: [...before, ...ids, ...after].slice(0, MAX_PLACED) } });
  });
}

/** Custom: the rows as kept (the store's order, the one source of truth for it), shown at once whatever page the
 * server last answered with: the rows placed so far first, in their order, then the rest as the server ranked them. */
const placedFirst = (ids: string[], placed: string[] | undefined) => {
  if (!placed?.length) return ids;
  const at = new Map(placed.map((id, i) => [id, i]));
  return [...ids].sort((p, q) => (at.get(p) ?? Infinity) - (at.get(q) ?? Infinity));
};

/** The rows' values: in the server's order when it ranked them (each card says its row), else by value. */
const rowsOf = (items: CardT[], a: string | string[]) => items.length && items[0].row != null ? [...new Set(items.map(i => valueOf(i, a)))] : distinct(items, a);

function Groups({ items, a, index }: { items: CardT[]; a: string | string[]; index: Index }) {
  const by = bucket(items, i => valueOf(i, a)), within = useMemo(() => [a], [a]);
  const box = useRef<HTMLDivElement>(null);
  useFlip(box);  // a group that changes place (a new image puts it first) slides there
  const vs = rowsOf(items, a), idOf = (v: string) => by.get(v)![0].row_id ?? v;
  const custom = useUi(sorted) && vs.every(v => by.get(v)![0].row_id);
  const placed = useUi(u => u.rowOrder[[a].flat().join(',')]);
  const order = useRowOrder([a].flat().join(','), custom ? placedFirst(vs.map(idOf), placed) : vs.map(idOf));
  const at = new Map(order.ids.map((id, i) => [id, i]));
  const shown = custom ? [...vs].sort((p, q) => (at.get(idOf(p)) ?? 0) - (at.get(idOf(q)) ?? 0)) : vs;
  return <div ref={box}>{shown.map(v => <section key={v} data-flip={v} {...(custom ? order.row(idOf(v)) : {})}>
    <div className={s.group} data-group={v}>{custom && <SortHandle {...order.handle(idOf(v), `Move ${v}`)} />}{axisLabel(a)} <RowName it={by.get(v)![0]} a={a} /> <small>{by.get(v)!.length}</small></div>
    <Grid items={by.get(v)!} index={index} within={within} />
  </section>)}</div>;
}

function Matrix({ items, x, y, index }: { items: CardT[]; x: string[]; y: string[]; index: Index }) {
  const R0 = rowsOf(items, x), C0 = distinct(items, y), by = bucket(items, i => cellKey(i, x, y));
  const first = useMemo(() => { const m = new Map<string, CardT>(); for (const it of items) { const v = valueOf(it, x); if (!m.has(v)) m.set(v, it); } return m; }, [items, x]);
  const idOf = (r: string) => first.get(r)?.row_id ?? r;
  const custom = useUi(sorted) && R0.every(r => first.get(r)?.row_id);
  const placed = useUi(u => u.rowOrder[x.join(',')]);
  const rowOrder = useRowOrder(x.join(','), custom ? placedFirst(R0.map(idOf), placed) : R0.map(idOf));
  // the columns: all of them are on the page, so their order is the page's own (kept by their values)
  const ckey = y.join(','), kept = useUi(u => u.colOrder[ckey]);
  const C1 = custom && kept ? [...C0].sort((p, q) => (kept.indexOf(p) + 1 || 1e9) - (kept.indexOf(q) + 1 || 1e9)) : C0;
  const colOrder = useSortable(C1, ids => { const s = ui(), list = s.colOrder[ckey] ?? []; s.set({ colOrder: { ...s.colOrder, [ckey]: [...ids, ...list.filter(v => !ids.includes(v))] } }); }, 'x');
  const at = new Map(rowOrder.ids.map((id, i) => [id, i]));
  const R = custom ? [...R0].sort((p, q) => (at.get(idOf(p)) ?? 0) - (at.get(idOf(q)) ?? 0)) : R0;
  const C = custom ? colOrder.ids : C0;
  const rowProps = (r: string, cls?: string) => { const p = custom ? rowOrder.row(idOf(r)) : {}; return { ...p, className: [cls, p.className as string | undefined].filter(Boolean).join(' ') || undefined }; };
  const grip = (r: string) => custom ? <SortHandle {...rowOrder.handle(idOf(r), `Move ${r}`)} /> : null;
  const except = useMemo(() => [...x, ...y], [x, y]), within = useMemo(() => [x, y], [x, y]);
  const phone = usePhone();  // no room for a column of row names: each row's name on a line above it
  const box = useRef<HTMLTableElement>(null);
  useFlip(box);  // a row that changes place (a new image puts it first) slides there
  const cells = (r: string) => C.map(c =>
    <td key={c}><div className={s.cell}><Cards items={by.get(r + '\u0000' + c) || EMPTY} index={index} except={except} within={within} /></div></td>);
  const folded = useFolded(box, !phone, narrow(x.length));
  return <table ref={box} className={s.matrix} data-phone={phone || undefined} data-folded={folded || undefined} style={{ '--strip': narrow(x.length) + 'px' } as React.CSSProperties}>
    <thead><tr>{!phone && <th className={s.corner}><span>{axisLabel(x)} \ {axisLabel(y)}</span></th>}{C.map(c => <th key={c} {...(custom ? colOrder.row(c) : {})}>
      {custom && <SortHandle {...colOrder.handle(c, `Move ${c}`)} />}{c}</th>)}</tr></thead>
    <tbody>{R.map(r => phone
      ? <Fragment key={r}><tr {...rowProps(r, s.named)} data-flip={r + '\u0000name'}><th colSpan={C.length}><span>{grip(r)}<RowName it={first.get(r)!} a={x} /></span></th></tr><tr {...rowProps(r)} data-flip={r}>{cells(r)}</tr></Fragment>
      : <tr key={r} {...rowProps(r)} data-flip={r}><th className={s.r}><div className={s.rname}>{grip(r)}<RowName it={first.get(r)!} a={x} /></div>
          <Tip label={<RowName it={first.get(r)!} a={x} />}><span className={s.strip} aria-hidden={!folded}><span>{folded && grip(r)}<span className={s.upward}>{shortParts(first.get(r)!, x).map((l, i) => <span key={i}>{l}</span>)}</span></span></span></Tip></th>{cells(r)}</tr>)}</tbody>
  </table>;
}

export const Body = memo(function Body({ items, mode, group, x, y }: { items: CardT[]; mode: string; group: string; x: string[]; y: string[] }) {
  const index = useMemo(() => new Map(items.map((it, i) => [it, i])), [items]);
  if (mode === 'compare') return y.length ? <Matrix items={items} x={x} y={y} index={index} /> : <Groups items={items} a={x} index={index} />;
  return group ? <Groups items={items} a={group} index={index} /> : <Grid items={items} index={index} />;
});
