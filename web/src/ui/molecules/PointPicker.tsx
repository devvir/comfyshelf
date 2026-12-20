// Points on a picture: a click adds one where it lands (at most `max`: past that, a click moves the last one), a click
// on a point takes it away. Points are in the picture's own pixels (its natural size), whatever size it is shown at,
// so a model reading the same picture finds them where they were clicked. Each ring is drawn where the picture is
// shown, measured as it is laid out (a tall picture is narrower than the space it sits in). shown: another picture
// of the same size in its place (what the points found); busy: that picture is on its way. hint: under the picture.
import { useEffect, useRef, useState } from 'react';
import { Loader } from '../atoms';
import s from './PointPicker.module.css';

export type Point = { x: number; y: number };

export function PointPicker({ src, shown: other, busy, value, onChange, label, hint, max = Infinity }: {
  src: string; shown?: string | null; busy?: boolean; value: Point[]; onChange: (v: Point[]) => void; label: string; hint?: string; max?: number;
}) {
  const img = useRef<HTMLImageElement>(null);
  const [size, setSize] = useState<{ w: number; h: number } | null>(null);   // the picture's own pixels
  const [laid, setLaid] = useState<{ w: number; h: number } | null>(null);   // as it is laid out now
  useEffect(() => {
    const el = img.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setLaid({ w: el.clientWidth, h: el.clientHeight }));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  const add = (e: React.MouseEvent<HTMLImageElement>) => {
    if (!size) return;
    const r = e.currentTarget.getBoundingClientRect();
    const p = { x: Math.round((e.clientX - r.left) / r.width * size.w), y: Math.round((e.clientY - r.top) / r.height * size.h) };
    onChange(value.length >= max ? [...value.slice(0, max - 1), p] : [...value, p]);
  };
  return <div className={s.wrap}>
    <div className={s.picker} aria-busy={busy || undefined}>
      <img ref={img} src={other || src} alt={label} draggable={false} onClick={add}
        onLoad={e => { if (!size) setSize({ w: e.currentTarget.naturalWidth, h: e.currentTarget.naturalHeight }); setLaid({ w: e.currentTarget.clientWidth, h: e.currentTarget.clientHeight }); }} />
      {size && laid && value.map((p, i) => <button key={`${p.x},${p.y},${i}`} type="button" className={s.point} aria-label={`Remove point ${i + 1}`}
        style={{ left: p.x / size.w * laid.w, top: p.y / size.h * laid.h }} onClick={() => onChange(value.filter((_, j) => j !== i))} />)}
      {busy && <span className={s.busy}><Loader size="xs" /></span>}
    </div>
    {hint && <small className={s.hint}>{hint}</small>}
  </div>;
}
