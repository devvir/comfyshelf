// Zoom and pan for an image inside a box: wheel or trackpad pinch, touch pinch, drag to pan, and − + reset
// in the corner (on hover). The view stays while the image's src changes (the live preview's frames). With
// onSwipe, a finger swept across the image at its natural size reports its direction (the next or previous one).
import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from 'react';
import { Button, IconButton } from '../atoms';
import s from './Zoomable.module.css';

const MAX = 8, STEP = 1.5;

/** Zoom from outside (keys + − 0). */
export interface ZoomApi { in: () => void; out: () => void; reset: () => void }

interface Props extends React.HTMLAttributes<HTMLDivElement> {
  src: string | null; alt?: string; imgStyle?: React.CSSProperties; onImgLoad?: () => void; children?: React.ReactNode;
  onSwipe?: (to: 'left' | 'right') => void;  // one finger swept across, not zoomed in
  onSingleClick?: () => void;  // a click on the image that isn't a pan, nor the first of a double-click (that's onDoubleClick's)
}
const DBL_MS = 250, STILL = 4;  // ms to wait for a second click; px a click may move
const SWIPE = 60;  // px across for a swipe, and twice as far across as down

export const Zoomable = forwardRef<ZoomApi, Props>(function Zoomable({ src, alt = '', imgStyle, onImgLoad, onSingleClick, onSwipe, children, className, ...rest }, ref) {
  const down = useRef<{ x: number; y: number } | null>(null), sweep = useRef<{ x: number; y: number } | null>(null), single = useRef<ReturnType<typeof setTimeout>>(undefined);
  const box = useRef<HTMLDivElement>(null), img = useRef<HTMLImageElement>(null);
  const z = useRef({ s: 1, x: 0, y: 0 });
  const [pct, setPct] = useState('1×');
  const [zoomed, setZoomed] = useState(false);
  const [panning, setPanning] = useState(false);

  // the image's layout box on screen, without the transform (transform-origin is its top left corner)
  const base = (i: HTMLImageElement) => {
    const c = box.current!.getBoundingClientRect();
    return { left: c.left + box.current!.clientLeft + i.offsetLeft, top: c.top + box.current!.clientTop + i.offsetTop, w: i.offsetWidth, h: i.offsetHeight };
  };
  // smaller than the box: centred; larger: no empty space at the edges
  const clampPan = (i: HTMLImageElement) => {
    const c = box.current!.getBoundingClientRect(), b = base(i), v = z.current;
    const fit = (t: number, off: number, size: number, room: number) => size <= room ? (room - size) / 2 - off : Math.min(-off, Math.max(room - size - off, t));
    v.x = fit(v.x, b.left - c.left, b.w * v.s, c.width);
    v.y = fit(v.y, b.top - c.top, b.h * v.s, c.height);
  };
  const apply = () => {
    const i = img.current, v = z.current; if (!i || !box.current) return;
    if (v.s <= 1) { v.s = 1; v.x = 0; v.y = 0; } else clampPan(i);
    i.style.transform = v.s === 1 ? '' : `translate(${v.x}px,${v.y}px) scale(${v.s})`;
    setPct((v.s < 10 ? v.s.toFixed(1).replace(/\.0$/, '') : String(Math.round(v.s))) + '×');
    setZoomed(v.s > 1);
  };
  const zoomAt = (k: number, cx: number, cy: number) => {
    const i = img.current, v = z.current; if (!i) return;
    const b = base(i), sc = Math.max(1, Math.min(MAX, v.s * k)), kk = sc / v.s;
    const px = cx - b.left, py = cy - b.top;  // the point under the cursor stays in place
    v.x = px - (px - v.x) * kk; v.y = py - (py - v.y) * kk; v.s = sc;
    apply();
  };
  const center = (k: number) => { const c = box.current!.getBoundingClientRect(); zoomAt(k, c.left + c.width / 2, c.top + c.height / 2); };
  const api: ZoomApi = { in: () => center(STEP), out: () => center(1 / STEP), reset: () => { z.current.s = 1; apply(); } };
  useImperativeHandle(ref, () => api);

  useEffect(() => {
    const el = box.current!;
    const wheel = (e: WheelEvent) => {
      if (!img.current) return;
      e.preventDefault();
      const dy = e.deltaY * (e.deltaMode === 1 ? 16 : 1);
      zoomAt(Math.exp(-dy * (e.ctrlKey ? 0.01 : 0.0015)), e.clientX, e.clientY);  // ctrlKey: trackpad pinch
    };
    el.addEventListener('wheel', wheel, { passive: false });
    const ro = new ResizeObserver(apply);  // the panel or preview resized
    ro.observe(el);
    return () => { el.removeEventListener('wheel', wheel); ro.disconnect(); };
  }, []);  // eslint-disable-line react-hooks/exhaustive-deps

  // pointers: one drags (when zoomed), two pinch
  const pts = useRef(new Map<number, { x: number; y: number }>()), last = useRef<{ x: number; y: number; d?: number } | null>(null);
  const gesture = () => {
    const p = [...pts.current.values()];
    if (p.length < 2) return p[0] ? { x: p[0].x, y: p[0].y } : null;
    return { x: (p[0].x + p[1].x) / 2, y: (p[0].y + p[1].y) / 2, d: Math.hypot(p[0].x - p[1].x, p[0].y - p[1].y) };
  };
  const up = (e: React.PointerEvent) => {
    if (!pts.current.delete(e.pointerId)) return;
    last.current = gesture();
    if (pts.current.size) return;
    setPanning(false);
    const w = sweep.current; sweep.current = null;
    if (!w || !onSwipe || e.type !== 'pointerup') return;
    const dx = e.clientX - w.x, dy = e.clientY - w.y;
    if (Math.abs(dx) >= SWIPE && Math.abs(dx) > 2 * Math.abs(dy)) onSwipe(dx < 0 ? 'left' : 'right');
  };

  return (
    <div ref={box} className={`${s.box} ${className || ''}`} data-zoomed={zoomed || undefined} data-panning={panning || undefined} {...rest}
      onPointerDown={e => {
        down.current = { x: e.clientX, y: e.clientY };
        if (!img.current || (e.target as Element).closest('[data-ztools], [data-nozoom]') || (e.pointerType === 'mouse' && e.button !== 0)) return;
        if (z.current.s === 1 && e.pointerType === 'mouse') return;  // nothing to pan; leaves clicks and double-clicks alone
        e.preventDefault();
        // a swipe: one finger, at the natural size; a second finger or a zoom calls it off
        sweep.current = !pts.current.size && z.current.s === 1 && e.pointerType !== 'mouse' ? { x: e.clientX, y: e.clientY } : null;
        pts.current.set(e.pointerId, { x: e.clientX, y: e.clientY });
        e.currentTarget.setPointerCapture(e.pointerId);
        setPanning(true);
        last.current = gesture();
      }}
      onPointerMove={e => {
        if (!pts.current.has(e.pointerId)) return;
        pts.current.set(e.pointerId, { x: e.clientX, y: e.clientY });
        const g = gesture()!, l = last.current!, v = z.current;
        v.x += g.x - l.x; v.y += g.y - l.y;
        if (g.d && l.d) zoomAt(g.d / l.d, g.x, g.y); else apply();
        if (v.s > 1) sweep.current = null;
        last.current = g;
      }}
      onPointerUp={up} onPointerCancel={up}
      onClick={e => {
        rest.onClick?.(e);
        const d = down.current;
        if (!onSingleClick || !img.current || (e.target as Element).closest('[data-ztools], [data-nozoom]') || !d || Math.hypot(e.clientX - d.x, e.clientY - d.y) > STILL) return;
        clearTimeout(single.current);
        if (e.detail === 1) single.current = setTimeout(onSingleClick, DBL_MS);
      }}>
      {src && <img ref={img} src={src} alt={alt} draggable={false} style={imgStyle} onLoad={() => { apply(); onImgLoad?.(); }} />}
      {children}
      {src && <div className={s.tools} data-ztools onDoubleClick={e => e.stopPropagation()}>
        <IconButton icon="minus" iconSize={15} size="sm" label="Zoom out" keys="−" onClick={api.out} />
        <span className={s.pct}>{pct}</span>
        <IconButton icon="plus" iconSize={15} size="sm" label="Zoom in" keys="+" onClick={api.in} />
        <Button tone="quiet" size="compact-xs" title="Reset (0)" onClick={api.reset}>Reset</Button>
      </div>}
    </div>
  );
});
