// A stack of cards: variations of one picture (lib/stack.ts). Shown as its top card with the next ones peeking
// behind and a count; held under the pointer for a moment it fans out so any card can be picked; the count opens
// the stack on its own (session.stack). With a layer picked in the toolbar, it shows its card of that layer, or
// the nearest below (blurred) or above (faded) when it has none there, so every stack keeps its place. Each
// stacked card carries its Z value. On touch, a long press fans the stack out.
import { memo, useEffect, useRef, useState } from 'react';
import type { Card as CardT } from '../../api/types';
import { atLayer, type Stack as StackT } from '../../lib/stack';
import { useSession } from '../../store/session';
import { Card } from './Card';
import s from './Stack.module.css';

const PEEK = 3;      // cards shown behind the top one, at most
const FAN_MS = 600;  // held before fanning out

type Index = Map<CardT, number>;

export const Stack = memo(function Stack({ st, layers, layer, index }: { st: StackT; layers: string[]; layer: string | null; index: Index }) {
  const current = useSession(x => x.current), picked = useSession(x => x.picked);
  const [fan, setFan] = useState(false);
  const timer = useRef<number | undefined>(undefined);
  useEffect(() => () => window.clearTimeout(timer.current), []);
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
  return <div className={s.stack} data-fan={fan || undefined} style={{ '--peek': Math.min(PEEK, n - 1) } as React.CSSProperties}
    onPointerEnter={e => { if (e.pointerType === 'mouse') timer.current = window.setTimeout(() => setFan(true), FAN_MS); }}
    onPointerLeave={() => { window.clearTimeout(timer.current); setFan(false); }}
    onPointerDown={e => { if (e.pointerType !== 'mouse') timer.current = window.setTimeout(() => setFan(true), FAN_MS); }}  // a long press
    onPointerUp={() => window.clearTimeout(timer.current)} onPointerCancel={() => window.clearTimeout(timer.current)}>
    {fan
      ? <div className={s.fanned}>{st.cards.map(it => <div key={it.id} className={s.fanCard}>{card(it, tagOf(it))}</div>)}</div>
      : <>
        {st.cards.slice(1, 1 + PEEK).map((it, i) => <div key={it.id} className={s.behind} style={{ '--k': i + 1 } as React.CSSProperties} aria-hidden />)}
        <div className={s.top}>{card(st.cards[0], tagOf(st.cards[0]))}</div>
      </>}
    <button type="button" className={s.count} title={`${n} variations: ${st.layers.join(', ')}. Open the stack`}
      onClick={e => { e.stopPropagation(); useSession.getState().set({ stack: st.cards.map(c => c.id) }); }}>{n}</button>
  </div>;
});
