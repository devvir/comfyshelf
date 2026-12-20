// Points on a picture: a click adds one where it lands, a click on a point takes it away. Points are in the
// picture's own pixels (its natural size), whatever size it is shown at, so a model reading the same picture finds
// them where they were clicked.
import { useState } from 'react';
import s from './PointPicker.module.css';

export type Point = { x: number; y: number };

export function PointPicker({ src, value, onChange, label }: { src: string; value: Point[]; onChange: (v: Point[]) => void; label: string }) {
  const [size, setSize] = useState<{ w: number; h: number } | null>(null);
  const add = (e: React.MouseEvent<HTMLImageElement>) => {
    if (!size) return;
    const r = e.currentTarget.getBoundingClientRect();
    onChange([...value, { x: Math.round((e.clientX - r.left) / r.width * size.w), y: Math.round((e.clientY - r.top) / r.height * size.h) }]);
  };
  return <div className={s.picker} data-ready={size ? '' : undefined}>
    <img src={src} alt={label} draggable={false} onClick={add}
      onLoad={e => setSize({ w: e.currentTarget.naturalWidth, h: e.currentTarget.naturalHeight })} />
    {size && value.map((p, i) => <button key={`${p.x},${p.y},${i}`} type="button" className={s.point} aria-label={`Remove point ${i + 1}`}
      style={{ left: `${100 * p.x / size.w}%`, top: `${100 * p.y / size.h}%` }} onClick={() => onChange(value.filter((_, j) => j !== i))} />)}
  </div>;
}
