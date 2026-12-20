// Points on a picture: a click adds one where it lands, a click on a point takes it away. Points are in the
// picture's own pixels (its natural size), whatever size it is shown at, so a model reading the same picture finds
// them where they were clicked. Each ring is drawn where the picture is shown, measured as it is laid out (a tall
// picture is narrower than the space it sits in).
import { useEffect, useRef, useState } from 'react';
import s from './PointPicker.module.css';

export type Point = { x: number; y: number };

export function PointPicker({ src, value, onChange, label }: { src: string; value: Point[]; onChange: (v: Point[]) => void; label: string }) {
  const img = useRef<HTMLImageElement>(null);
  const [size, setSize] = useState<{ w: number; h: number } | null>(null);   // the picture's own pixels
  const [shown, setShown] = useState<{ w: number; h: number } | null>(null); // as it is laid out now
  useEffect(() => {
    const el = img.current;
    if (!el) return;
    const read = () => setShown({ w: el.clientWidth, h: el.clientHeight });
    const ro = new ResizeObserver(read);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);
  const add = (e: React.MouseEvent<HTMLImageElement>) => {
    if (!size) return;
    const r = e.currentTarget.getBoundingClientRect();
    onChange([...value, { x: Math.round((e.clientX - r.left) / r.width * size.w), y: Math.round((e.clientY - r.top) / r.height * size.h) }]);
  };
  return <div className={s.picker}>
    <img ref={img} src={src} alt={label} draggable={false} onClick={add}
      onLoad={e => { setSize({ w: e.currentTarget.naturalWidth, h: e.currentTarget.naturalHeight }); setShown({ w: e.currentTarget.clientWidth, h: e.currentTarget.clientHeight }); }} />
    {size && shown && value.map((p, i) => <button key={`${p.x},${p.y},${i}`} type="button" className={s.point} aria-label={`Remove point ${i + 1}`}
      style={{ left: p.x / size.w * shown.w, top: p.y / size.h * shown.h }} onClick={() => onChange(value.filter((_, j) => j !== i))} />)}
  </div>;
}
