// Boxes on a picture, each a part of it: dragging on the picture draws one, dragging a box moves it, its corners and
// sides resize it, its cross takes it away. With the keyboard: the arrow keys move the box in focus, with Shift they
// resize it, Delete takes it away. A box is [left, top, width, height] in shares of the picture, so it says the same
// whatever size the picture is shown at. Which boxes there are is the caller's: one drawn is given to it (onDraw).
import { useRef, useState } from 'react';
import { IconButton } from '../atoms';
import s from './BoxPicker.module.css';

export type Box = [number, number, number, number];
export interface PickedBox { key: string; box: Box; label: string }

const LEAST = 0.03, HANDLES = ['nw', 'n', 'ne', 'e', 'se', 's', 'sw', 'w'] as const;
type Handle = typeof HANDLES[number];
const inside = (v: number, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, v));
const kept = (b: Box): Box => b.map(v => Math.round(v * 10000) / 10000) as Box;

/** A box with one of its sides or corners moved by this much. */
export function resized([x, y, w, h]: Box, at: Handle, dx: number, dy: number): Box {
  let [l, t, r, b] = [x, y, x + w, y + h];
  if (at.includes('w')) l = inside(l + dx, 0, r - LEAST);
  if (at.includes('e')) r = inside(r + dx, l + LEAST, 1);
  if (at.includes('n')) t = inside(t + dy, 0, b - LEAST);
  if (at.includes('s')) b = inside(b + dy, t + LEAST, 1);
  return kept([l, t, r - l, b - t]);
}
export const moved = ([x, y, w, h]: Box, dx: number, dy: number): Box => kept([inside(x + dx, 0, 1 - w), inside(y + dy, 0, 1 - h), w, h]);

type Drag = { x: number; y: number; from: Box | null; key: string | null; at: Handle | 'move' | 'draw' };

export function BoxPicker({ src, alt, boxes, active, onActive, onChange, onDraw, onRemove }: { src: string; alt: string; boxes: PickedBox[]; active: string | null;
  onActive: (key: string) => void; onChange: (key: string, box: Box) => void; onDraw: (box: Box) => void; onRemove: (key: string) => void }) {
  const area = useRef<HTMLDivElement>(null), drag = useRef<Drag | null>(null), [drawing, setDrawing] = useState<Box | null>(null);
  const share = (e: { clientX: number; clientY: number }) => { const r = area.current!.getBoundingClientRect(); return [inside((e.clientX - r.left) / r.width), inside((e.clientY - r.top) / r.height)] as const; };
  const start = (e: React.PointerEvent, at: Drag['at'], b?: PickedBox) => {
    if (e.button !== 0) return;
    e.preventDefault(); e.stopPropagation();
    area.current!.setPointerCapture(e.pointerId);
    const [x, y] = share(e);
    drag.current = { x, y, from: b?.box ?? null, key: b?.key ?? null, at };
    if (b) onActive(b.key);
  };
  const go = (e: React.PointerEvent) => {
    const d = drag.current;
    if (!d) return;
    const [x, y] = share(e);
    if (d.at === 'draw') setDrawing(kept([Math.min(x, d.x), Math.min(y, d.y), Math.abs(x - d.x), Math.abs(y - d.y)]));
    else onChange(d.key!, d.at === 'move' ? moved(d.from!, x - d.x, y - d.y) : resized(d.from!, d.at, x - d.x, y - d.y));
  };
  const end = () => {
    if (drag.current?.at === 'draw' && drawing && drawing[2] >= LEAST && drawing[3] >= LEAST) onDraw(drawing);  // (a click draws nothing)
    drag.current = null; setDrawing(null);
  };
  const keys = (e: React.KeyboardEvent, b: PickedBox) => {
    const by = { ArrowLeft: [-0.01, 0], ArrowRight: [0.01, 0], ArrowUp: [0, -0.01], ArrowDown: [0, 0.01] }[e.key];
    if (by) onChange(b.key, e.shiftKey ? resized(b.box, 'se', by[0], by[1]) : moved(b.box, by[0], by[1]));
    else if (e.key === 'Delete' || e.key === 'Backspace') onRemove(b.key);
    else return;
    e.preventDefault(); e.stopPropagation();
  };
  const place = ([x, y, w, h]: Box) => ({ left: `${x * 100}%`, top: `${y * 100}%`, width: `${w * 100}%`, height: `${h * 100}%` });
  return <div ref={area} className={s.area} data-some={boxes.length > 0 || undefined} onPointerDown={e => start(e, 'draw')} onPointerMove={go} onPointerUp={end} onPointerCancel={() => { drag.current = null; setDrawing(null); }}>
    <img className={s.picture} src={src} alt={alt} draggable={false} />
    {boxes.map(b => <div key={b.key} role="group" tabIndex={0} aria-label={`Part: ${b.label}`} data-box data-active={b.key === active || undefined} className={s.box} style={place(b.box)}
      onPointerDown={e => start(e, 'move', b)} onFocus={() => onActive(b.key)} onKeyDown={e => keys(e, b)}>
      <span className={s.label}>{b.label}</span>
      <span className={s.close} onPointerDown={e => e.stopPropagation()}><IconButton icon="close" label={`Remove the part: ${b.label}`} tip={false} size={22} iconSize={13} onClick={() => onRemove(b.key)} /></span>
      {HANDLES.map(h => <span key={h} className={s.handle} data-at={h} onPointerDown={e => start(e, h, b)} />)}
    </div>)}
    {drawing && <div className={s.box} data-active style={place(drawing)} />}
  </div>;
}
