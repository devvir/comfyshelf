// A stack of cards: variations of one picture (lib/stack.ts). At rest it looks like a neat pile: the top card, with the
// edges of the next two behind it. Held under the pointer for two seconds (or a long
// press) it unfolds over the page (StackPanel.tsx), a preview that folds back when the pointer leaves. A click on
// the top card, on the count, or on the preview's pin pins it: the panel then stands over the gallery as the
// gallery itself (GalleryView.tsx). With a layer picked in the toolbar, the stack shows its card of that layer, or
// the nearest below (blurred) or above (faded).
import { memo, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { createPortal } from 'react-dom';
import type { Card as CardT } from '../../api/types';
import { atLayer, pinOf, type Stack as StackT } from '../../lib/stack';
import { useSession } from '../../store/session';
import { useUi } from '../../store/ui';
import { clickCard } from './actions';
import { Card } from './Card';
import { StackPanel } from './StackPanel';
import { galleryItems } from './useGallery';
import s from './Stack.module.css';

const HOLD_MS = 2000;  // held before the preview unfolds
export const PASS = 'stack:pass';  // sent to a stack's element: open for the arrows to walk through

type Index = Map<CardT, number>;

/** The pinned stack's zoom: its own, or the gallery's cards scaled up. */
export function useStackZoom() { const own = useSession(x => x.stackZoom), thumb = useUi(u => u.thumb); return own ?? Math.round(thumb * 1.3); }

/** The preview: the panel over the page, in the middle of the window, grown out of the stack. */
function Preview({ st, at, draw, onEnter, onLeave, onPin }: { st: StackT; at: DOMRect; draw: (it: CardT, tag?: string) => React.ReactNode; onEnter: () => void; onLeave: () => void; onPin: () => void }) {
  const z = useUi(u => u.z), zoom = useStackZoom();
  const [out, setOut] = useState(false);
  useLayoutEffect(() => { const r = requestAnimationFrame(() => setOut(true)); return () => cancelAnimationFrame(r); }, []);
  const origin = `${at.left + at.width / 2 - 8}px ${at.top + at.height / 2 - 8}px`;  // the stack's centre, in the preview's box
  return createPortal(
    <div className={s.preview} data-out={out || undefined}>
      <StackPanel st={st} z={z} zoom={zoom} pinned={false} draw={draw} onPin={onPin} style={{ transformOrigin: origin }} onPointerEnter={onEnter} onPointerLeave={onLeave} />
    </div>, document.body);
}

export const Stack = memo(function Stack({ st, layers, layer, index, except, within }: {
  st: StackT; layers: string[]; layer: string | null; index: Index; except?: string[]; within?: (string | string[])[];
}) {
  // only what concerns this stack's own cards: a stack elsewhere does not draw again when the selection moves
  const current = useSession(x => st.cards.some(c => c.id === x.current) ? x.current : null);
  const pickedIds = useSession(x => st.cards.filter(c => x.picked.has(c.id)).map(c => c.id).join());
  const picked = useMemo(() => new Set(pickedIds ? pickedIds.split(',').map(Number) : []), [pickedIds]);
  const anyPinned = useSession(x => !!x.stack);
  const [at, setAt] = useState<DOMRect | null>(null);
  const timer = useRef<number | undefined>(undefined), root = useRef<HTMLDivElement>(null);
  useEffect(() => () => window.clearTimeout(timer.current), []);
  const rect = () => root.current?.querySelector<HTMLElement>('[data-i]')?.getBoundingClientRect() ?? root.current?.getBoundingClientRect() ?? null;
  const disarm = () => window.clearTimeout(timer.current);
  const arm = () => { disarm(); timer.current = window.setTimeout(() => setAt(rect()), HOLD_MS); };
  const leave = () => { disarm(); timer.current = window.setTimeout(() => setAt(null), 150); };  // a moment: the pointer may be crossing onto the preview
  const pin = (passing = false) => { disarm(); setAt(null); useSession.getState().set({ stack: pinOf(st, except, within, passing), anchor: null, picked: new Set() }); };
  const pass = useRef(pin); pass.current = pin;
  useEffect(() => {  // the arrows reached this stack (actions.ts: walk): it opens for them to walk through
    const el = root.current; if (!el) return;
    const h = () => pass.current(true);
    el.addEventListener(PASS, h);
    return () => el.removeEventListener(PASS, h);
  });
  useEffect(() => {  // scrolling or resizing: a preview would be left behind
    if (!at) return;
    const close = () => setAt(null);
    window.addEventListener('scroll', close, true); window.addEventListener('resize', close);
    return () => { window.removeEventListener('scroll', close, true); window.removeEventListener('resize', close); };
  }, [at]);
  const tagOf = (it: CardT) => st.layers[st.cards.indexOf(it)];
  const draw = (it: CardT, tag?: string) => <Card key={it.id} it={it} i={index.get(it)!} current={it.id === current} picked={picked.has(it.id)} tag={tag} />;
  if (st.cards.length === 1 && !layer) return draw(st.cards[0]);
  if (layer) {
    const hit = atLayer(st, layers, layer);
    if (!hit) return <div className={s.slot} />;
    return <div className={s.layer} data-where={hit.where}>{draw(hit.card, tagOf(hit.card))}{hit.where !== 'here' && <span className={s.none}>none at {layer}</span>}</div>;
  }
  const open = !!at && !anyPinned;
  const top = st.cards.find(c => c.id === current) ?? st.cards[0];  // the card the arrows left it from, or a click picked in it, is on top
  return <div ref={root} className={s.stack} data-stack data-press="own" data-cell={st.cards.map(c => index.get(c)).join()} data-open={open || undefined}
    onPointerEnter={e => { if (e.pointerType === 'mouse' && !open && !anyPinned) arm(); }}
    onPointerOver={() => { if (open) disarm(); }}  // on the stack or on its preview (back from it, too): the preview stays
    onPointerLeave={() => (open ? leave() : disarm())}
    onPointerDown={e => { if (e.pointerType !== 'mouse' && !open && !anyPinned) arm(); }}  // a long press
    onPointerUp={disarm} onPointerCancel={disarm}
    onClickCapture={e => {  // a click opens the stack (pins it): its cards are then picked one by one, as in the gallery.
      const card = (e.target as Element).closest<HTMLElement>('[data-i]');  // With Ctrl or Shift the gallery picks the stack whole, as a cell
      const whole = (e.ctrlKey || e.metaKey || e.shiftKey) && root.current?.contains(card);
      if (anyPinned || !card || whole || (e.target as Element).closest('[data-select]')) return;  // its Select button: the gallery's (the stack whole)
      e.stopPropagation();
      const inPreview = !root.current?.contains(card), it = galleryItems()[+card.dataset.i!];
      pin();
      if (inPreview && it) clickCard(st.cards.indexOf(it), e);  // from here on the gallery's cards are the stack's
    }}>
    {st.cards.filter(c => c !== top).slice(0, 2).map((it, i) => <div key={it.id} className={s.behind} data-k={i + 1} aria-hidden>{it.thumb && <img src={it.thumb} alt="" draggable={false} loading="lazy" />}</div>)}
    <div className={s.top}>{draw(top)}</div>{/* no layer value on the pile: beside the count it reads as a second count */}
    <button type="button" className={s.count} title={`${st.cards.length} variations: ${st.layers.join(', ')}`} onClick={e => { e.stopPropagation(); pin(); }}>{st.cards.length}</button>
    {open && at && <Preview st={st} at={at} draw={draw} onEnter={disarm} onLeave={leave} onPin={() => pin()} />}
  </div>;
});
