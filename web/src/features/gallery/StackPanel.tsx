// A stack unfolded: its cards on a grid by their Z values, the first field across and the second down (images with
// the same values side by side in their cell), in a
// light translucent panel with a header row (the axes, the count, zoom, the pin). Two uses (Stack.tsx,
// GalleryView.tsx): a preview over the page while the pointer holds the stack, and pinned over the gallery,
// where it is the gallery for a while: the same clicks, keys and side panel, on this stack's images only.
// It has its own zoom (Ctrl+wheel, the − and + buttons) and pans (wheel, or dragging the space between cards).
import { useRef } from 'react';
import type { Card as CardT } from '../../api/types';
import { axisLabel, distinct, exact, fieldValue } from '../../lib/compare';
import type { Stack as StackT } from '../../lib/stack';
import { things } from '../../lib/format';
import { useSession } from '../../store/session';
import { IconButton } from '../../ui';
import s from './StackPanel.module.css';

export const ZOOM = { min: 120, max: 520, step: 20 };

export function StackPanel({ st, z, zoom, pinned, held = pinned, draw, onPin, style, ...rest }: {
  st: StackT; z: string[]; zoom: number; pinned: boolean; held?: boolean; draw: (it: CardT, tag?: string) => React.ReactNode; onPin: () => void;
} & React.ComponentPropsWithoutRef<'div'>) {
  const setZoom = (d: number) => useSession.getState().set({ stackZoom: Math.max(ZOOM.min, Math.min(ZOOM.max, zoom + d)) });
  const by = exact(z);  // a stack's cards differ by their own prompts, also where similar ones share a row
  const cols = distinct(st.cards, by[0]), rows = by[1] ? distinct(st.cards, by[1]) : [''];
  const cells = new Map<string, CardT[]>();
  st.cards.forEach(it => { const k = `${fieldValue(it, by[0])}\u0000${by[1] ? fieldValue(it, by[1]) : ''}`; cells.set(k, [...cells.get(k) || [], it]); });
  const tagOf = (it: CardT) => st.layers[st.cards.indexOf(it)];
  const body = useRef<HTMLDivElement>(null), drag = useRef<{ x: number; y: number; l: number; t: number } | null>(null);
  return <div className={s.panel} data-pinned={pinned || undefined} data-stack-panel style={{ '--pz': zoom + 'px', ...style } as React.CSSProperties} {...rest}>
    <div className={s.head}>
      <span className={s.axes}>{axisLabel(z[0])}{z[1] ? <> <small>×</small> {axisLabel(z[1])}</> : null}</span>
      <small className={s.n}>{things(st.cards)}</small>
      <span className={s.gap} />
      <IconButton icon="minus" label="Smaller" keys="Ctrl+wheel" size="sm" disabled={zoom <= ZOOM.min} onClick={() => setZoom(-ZOOM.step)} />
      <IconButton icon="plus" label="Larger" keys="Ctrl+wheel" size="sm" disabled={zoom >= ZOOM.max} onClick={() => setZoom(ZOOM.step)} />
      {/* held: it stays open until it is closed. Open over the gallery but not held: the arrows walk on out of it */}
      <IconButton icon={held ? 'pinned' : 'pin'} label={held ? 'Unpin' : 'Pin'} keys={held ? 'Esc' : undefined}
        size="sm" className={s.pin} data-on={held || undefined} onClick={onPin} />
    </div>
    <div ref={body} className={s.body}
      onPointerDown={e => {  // dragging the space between cards pans
        if (e.button !== 0 || (e.target as Element).closest('[data-i], button')) return;
        drag.current = { x: e.clientX, y: e.clientY, l: body.current!.scrollLeft, t: body.current!.scrollTop };
        body.current!.setPointerCapture(e.pointerId);
      }}
      onPointerMove={e => { const d = drag.current; if (d) { body.current!.scrollLeft = d.l - (e.clientX - d.x); body.current!.scrollTop = d.t - (e.clientY - d.y); } }}
      onPointerUp={() => { drag.current = null; }} onPointerCancel={() => { drag.current = null; }}>
      <div className={s.grid} style={{ gridTemplateColumns: `${z[1] ? 'auto' : '0'} repeat(${cols.length}, auto)` }}>
        <div className={s.corner} />
        {cols.map(c => <div key={c} className={s.across} title={`${axisLabel(z[0])} ${c}`}>{c}</div>)}
        {rows.map(r => <div key={r} className={s.row}>
          <div className={s.down} title={r ? `${axisLabel(z[1])} ${r}` : undefined}><span>{r}</span></div>
          {cols.map(c => <div key={c} className={s.cell}>
            {(cells.get(`${c}\u0000${r}`) || []).map(it => <div key={it.id} className={s.one}>{draw(it, tagOf(it))}</div>)}
          </div>)}
        </div>)}
      </div>
    </div>
  </div>;
}
