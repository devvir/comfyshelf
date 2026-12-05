// A stack of cards: variations of one picture (lib/stack.ts). At rest it looks like a stack: the top card, with the
// next two behind it, turned and pushed a little so they show. Held under the pointer (or a long press) it unfolds
// over the page: its cards laid out by their Z values, the first Z field across and the second down, scaled up, in
// a light translucent panel that folds back when the pointer leaves. A click on the top card unfolds it and keeps it
// open: clicks then go to the cards (the side panel, the menu); Esc or a click outside folds it. With a layer picked
// in the toolbar, the stack shows its card of that layer, or the nearest below (blurred) or above (faded).
import { memo, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import type { Card as CardT } from '../../api/types';
import { axisLabel, distinct, fieldValue } from '../../lib/compare';
import { atLayer, type Stack as StackT } from '../../lib/stack';
import { useSession } from '../../store/session';
import { useUi } from '../../store/ui';
import { Card } from './Card';
import s from './Stack.module.css';

const HOLD_MS = 500;   // held before unfolding
const SCALE = 1.3;     // unfolded cards, against the gallery's
const GAP = 12;        // between unfolded cards
const PAD = 16;        // the panel's padding
const LABEL = 22;      // room for the axis values
const TURN = [0, -5, 5];                 // the stacked pose (Stack.module.css): degrees turned, by place in the stack
const SHIFT = [[0, 0], [-6, -3], [6, -5]];  // ...and pushed, px

type Index = Map<CardT, number>;
type Draw = (it: CardT, tag?: string) => React.ReactNode;

/** The stack unfolded: a grid by its Z values (the first field across, the second down), over the page at the
 * stack's place. The cards slide out from their stacked pose. */
function Unfolded({ st, z, at, draw, pinned, onLeave }: { st: StackT; z: string[]; at: DOMRect; draw: Draw; pinned: boolean; onLeave: () => void }) {
  const [out, setOut] = useState(false);
  useLayoutEffect(() => { const r = requestAnimationFrame(() => setOut(true)); return () => cancelAnimationFrame(r); }, []);
  const cols = distinct(st.cards, z[0]), rows = z[1] ? distinct(st.cards, z[1]) : [''];
  const ox = PAD + (z[1] ? LABEL : 0), oy = PAD + LABEL;  // where the grid starts in the panel
  // scaled up, as far as the window allows
  const scale = Math.min(SCALE,
    (window.innerWidth - 16 - ox - PAD - (cols.length - 1) * GAP) / (cols.length * at.width),
    (window.innerHeight - 16 - oy - PAD - (rows.length - 1) * GAP) / (rows.length * at.height));
  const w = at.width * scale, h = at.height * scale;
  const gw = cols.length * (w + GAP) - GAP, gh = rows.length * (h + GAP) - GAP;
  const pw = gw + ox + PAD, ph = gh + oy + PAD;
  // the panel centred on the stack, kept on screen
  const left = Math.max(8, Math.min(at.left + at.width / 2 - pw / 2, window.innerWidth - pw - 8));
  const top = Math.max(8, Math.min(at.top + at.height / 2 - ph / 2, window.innerHeight - ph - 8));
  const cell = (it: CardT) => [cols.indexOf(fieldValue(it, z[0])), z[1] ? rows.indexOf(fieldValue(it, z[1])) : 0];
  const seen = new Map<string, number>();
  return createPortal(<>
    {pinned && <div className={s.backdrop} onClick={onLeave} />}
    <div className={s.panel} style={{ left, top, width: pw, height: ph }} data-out={out || undefined} data-pinned={pinned || undefined}
      onPointerLeave={pinned ? undefined : onLeave}>
      <div className={s.across} style={{ left: ox, top: PAD - 4, width: gw }}>
        {cols.map(c => <span key={c} style={{ width: w }} title={`${axisLabel(z[0])} ${c}`}>{c}</span>)}</div>
      {z[1] && <div className={s.down} style={{ left: PAD - 4, top: oy, height: gh }}>
        {rows.map(r => <span key={r} style={{ height: h }} title={`${axisLabel(z[1])} ${r}`}>{r}</span>)}</div>}
      <span className={s.axes}>{axisLabel(z[0])}{z[1] ? ` × ${axisLabel(z[1])}` : ''}</span>
      {st.cards.map((it, i) => {
        const [ci, ri] = cell(it), k = Math.min(i, 2);
        const dup = seen.get(`${ci},${ri}`) ?? 0; seen.set(`${ci},${ri}`, dup + 1);  // the same values twice: a small pile
        const to = `translate(${ox + ci * (w + GAP) + dup * 8}px, ${oy + ri * (h + GAP) + dup * 8}px) scale(${scale})`;
        const from = `translate(${at.left - left + SHIFT[k][0]}px, ${at.top - top + SHIFT[k][1]}px) rotate(${TURN[k]}deg)`;
        return <div key={it.id} className={s.cell} style={{ width: at.width, transform: out ? to : from, opacity: out || i < 3 ? 1 : 0, zIndex: out ? 1 + dup : 3 - k }}>
          {draw(it, st.layers[i])}</div>;
      })}
    </div>
  </>, document.body);
}

export const Stack = memo(function Stack({ st, layers, layer, index }: { st: StackT; layers: string[]; layer: string | null; index: Index }) {
  const current = useSession(x => x.current), picked = useSession(x => x.picked), pinnedIds = useSession(x => x.stack);
  const z = useUi(u => u.z);
  const [at, setAt] = useState<DOMRect | null>(null);
  const timer = useRef<number | undefined>(undefined), root = useRef<HTMLDivElement>(null);
  const pinned = !!pinnedIds && pinnedIds[0] === st.cards[0]?.id;
  useEffect(() => () => window.clearTimeout(timer.current), []);
  const rect = () => root.current?.querySelector<HTMLElement>('[data-i]')?.getBoundingClientRect() ?? root.current?.getBoundingClientRect() ?? null;
  const disarm = () => window.clearTimeout(timer.current);
  const arm = () => { disarm(); timer.current = window.setTimeout(() => setAt(rect()), HOLD_MS); };
  const fold = () => { disarm(); setAt(null); useSession.getState().set({ stack: null }); };
  const pin = () => { disarm(); setAt(a => a ?? rect()); useSession.getState().set({ stack: st.cards.map(c => c.id) }); };
  useEffect(() => { if (!pinned) setAt(null); }, [pinned]);  // folded from outside (Esc)
  useEffect(() => {  // scrolling or resizing: a preview would be left behind
    if (!at || pinned) return;
    const close = () => setAt(null);
    window.addEventListener('scroll', close, true); window.addEventListener('resize', close);
    return () => { window.removeEventListener('scroll', close, true); window.removeEventListener('resize', close); };
  }, [at, pinned]);
  const tagOf = (it: CardT) => st.layers[st.cards.indexOf(it)];
  const draw: Draw = (it, tag) => <Card key={it.id} it={it} i={index.get(it)!} current={it.id === current} picked={picked.has(it.id)} tag={tag} />;
  if (st.cards.length === 1 && !layer) return draw(st.cards[0]);
  if (layer) {
    const hit = atLayer(st, layers, layer);
    if (!hit) return <div className={s.slot} />;
    return <div className={s.layer} data-where={hit.where}>{draw(hit.card, tagOf(hit.card))}{hit.where !== 'here' && <span className={s.none}>none at {layer}</span>}</div>;
  }
  const open = !!at;
  return <div ref={root} className={s.stack} data-open={open || undefined}
    onPointerEnter={e => { if (e.pointerType === 'mouse' && !open) arm(); }}
    onPointerLeave={disarm}
    onPointerDown={e => { if (e.pointerType !== 'mouse' && !open) arm(); }}  // a long press
    onPointerUp={disarm} onPointerCancel={disarm}
    onClickCapture={e => {  // a click on the top card unfolds the stack and keeps it open; one in the preview keeps it open too
      if (pinned || !(e.target as Element).closest('[data-i]')) return;
      if (root.current?.contains(e.target as Node)) e.stopPropagation();  // the top card: not a pick
      pin();
    }}>
    {st.cards.slice(1, 3).map((it, i) => <div key={it.id} className={s.behind} data-k={i + 1} aria-hidden><img src={it.thumb} alt="" draggable={false} loading="lazy" /></div>)}
    <div className={s.top}>{draw(st.cards[0], tagOf(st.cards[0]))}</div>
    <button type="button" className={s.count} title={`${st.cards.length} variations: ${st.layers.join(', ')}`}
      onClick={e => { e.stopPropagation(); if (pinned) fold(); else pin(); }}>{st.cards.length}</button>
    {at && <Unfolded st={st} z={z} at={at} draw={draw} pinned={pinned} onLeave={() => (pinned ? fold() : setAt(null))} />}
  </div>;
});
