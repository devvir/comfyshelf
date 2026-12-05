// A stack of cards: variations of one picture (lib/stack.ts). Shown as its top card with the next ones peeking
// behind and a count; held under the pointer for a moment it fans out so any card can be picked; the count opens
// the stack on its own (session.stack). With a layer picked in the toolbar, it shows its card of that layer, or
// the nearest below (blurred) or above (faded) when it has none there, so every stack keeps its place. Each
// stacked card carries its Z value. On touch, a long press fans the stack out.
import { memo, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import type { Card as CardT } from '../../api/types';
import { atLayer, type Stack as StackT } from '../../lib/stack';
import { useSession } from '../../store/session';
import { Card } from './Card';
import s from './Stack.module.css';

const PEEK = 3;      // cards shown behind the top one, at most
const FAN_MS = 600;  // held before fanning out
const GAP = 10;      // between fanned cards

/** The fan: the stack's cards side by side, over the page at the stack's place, slid out from it. Stays while the
 * pointer is on it. */
function Fan({ st, at, card, onLeave }: { st: StackT; at: DOMRect; card: (it: CardT, tag?: string) => React.ReactNode; onLeave: () => void }) {
  const [out, setOut] = useState(false);
  useLayoutEffect(() => { const r = requestAnimationFrame(() => setOut(true)); return () => cancelAnimationFrame(r); }, []);
  const w = at.width, n = st.cards.length;
  const left = Math.max(8, Math.min(at.left, window.innerWidth - (n * (w + GAP) - GAP) - 8));  // kept on screen
  return createPortal(
    <div className={s.fan} style={{ left, top: at.top, width: n * (w + GAP) - GAP, '--w': `${w}px` } as React.CSSProperties}
      data-out={out || undefined} onPointerLeave={onLeave}>
      {st.cards.map((it, i) => <div key={it.id} className={s.fanCard} style={{ '--i': i, transform: out ? `translateX(${i * (w + GAP)}px)` : `translate(${Math.min(i, PEEK) * 5}px, ${Math.min(i, PEEK) * -5}px)`, zIndex: n - i } as React.CSSProperties}>
        {card(it, st.layers[i])}
      </div>)}
    </div>, document.body);
}

type Index = Map<CardT, number>;

export const Stack = memo(function Stack({ st, layers, layer, index }: { st: StackT; layers: string[]; layer: string | null; index: Index }) {
  const current = useSession(x => x.current), picked = useSession(x => x.picked);
  const [fan, setFan] = useState<DOMRect | null>(null);
  const timer = useRef<number | undefined>(undefined), root = useRef<HTMLDivElement>(null);
  useEffect(() => () => window.clearTimeout(timer.current), []);
  const open = () => { if (root.current) setFan(root.current.querySelector<HTMLElement>('[data-i]')?.getBoundingClientRect() ?? root.current.getBoundingClientRect()); };
  const arm = () => { window.clearTimeout(timer.current); timer.current = window.setTimeout(open, FAN_MS); };
  const disarm = () => window.clearTimeout(timer.current);
  const leave = () => { disarm(); timer.current = window.setTimeout(() => setFan(null), 120); };  // a moment: the pointer may be crossing onto the fan
  useEffect(() => {  // scrolling or resizing: the fan would be left behind
    if (!fan) return;
    const close = () => setFan(null);
    window.addEventListener('scroll', close, true); window.addEventListener('resize', close);
    return () => { window.removeEventListener('scroll', close, true); window.removeEventListener('resize', close); };
  }, [fan]);
  const tagOf = (it: CardT) => st.layers[st.cards.indexOf(it)];
  const card = (it: CardT, tag?: string) => <Card key={it.id} it={it} i={index.get(it)!} current={it.id === current} picked={picked.has(it.id)} tag={tag} />;
  if (st.cards.length === 1 && !layer) return card(st.cards[0]);
  if (layer) {
    const at = atLayer(st, layers, layer);
    if (!at) return <div className={s.slot} />;
    return <div className={s.layer} data-where={at.where} title={at.where === 'here' ? undefined : at.where === 'below' ? `${at.card && st.layers[st.cards.indexOf(at.card)]}: the layer below` : `${st.layers[st.cards.indexOf(at.card)]}: the layer above`}>
      {card(at.card, tagOf(at.card))}{at.where !== 'here' && <span className={s.none}>none at {layer}</span>}
    </div>;
  }
  const n = st.cards.length;
  return <div ref={root} className={s.stack} data-fan={fan ? '' : undefined} style={{ '--peek': Math.min(PEEK, n - 1) } as React.CSSProperties}
    onPointerEnter={e => { if (e.pointerType === 'mouse') { disarm(); if (!fan) arm(); } }}
    onPointerLeave={() => { if (fan) leave(); else disarm(); }}
    onPointerDown={e => { if (e.pointerType !== 'mouse') arm(); }}  // a long press
    onPointerUp={e => { if (e.pointerType !== 'mouse') disarm(); }} onPointerCancel={disarm}>
    {st.cards.slice(1, 1 + PEEK).map((it, i) => <div key={it.id} className={s.behind} style={{ '--k': i + 1, '--ar': it.width && it.height ? `${it.width}/${it.height}` : '3/4' } as React.CSSProperties} aria-hidden>
      <img src={it.thumb} alt="" draggable={false} loading="lazy" /></div>)}
    <div className={s.top}>{card(st.cards[0], tagOf(st.cards[0]))}</div>
    {fan && <Fan st={st} at={fan} card={card} onLeave={() => setFan(null)} />}
    <button type="button" className={s.count} title={`${n} variations: ${st.layers.join(', ')}. Open the stack`}
      onClick={e => { e.stopPropagation(); useSession.getState().set({ stack: st.cards.map(c => c.id) }); }}>{n}</button>
  </div>;
});
