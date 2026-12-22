// A small gauge for one figure that changes: a short name, a thin bar, and the figure in words. Its width is fixed
// whatever the figure, so what is beside it never moves.
import s from './Meter.module.css';

export interface MeterProps {
  label: string;           // a word: "CPU"
  value: number | null;    // 0-100; null: not known yet (the bar is empty, the text a dash)
  text?: string;           // the figure as shown; a percentage when left out
  title?: string;          // said on hover
  high?: number;           // from this value on, the gauge warns (default 90)
  chars?: number;          // the widest text it will show, in characters: the gauge is as wide whatever it says (default 4: "100%")
}

export function Meter({ label, value, text, title, high = 90, chars = 4 }: MeterProps) {
  const v = value == null ? null : Math.max(0, Math.min(100, value));
  return <span className={s.meter} role="meter" aria-label={label} aria-valuemin={0} aria-valuemax={100} aria-valuenow={v ?? undefined}
    aria-valuetext={v == null ? 'Not known' : text ?? `${Math.round(v)}%`} title={title} data-high={v != null && v >= high || undefined}>
    <span className={s.label}>{label}</span>
    <span className={s.bar}><span className={s.fill} style={{ width: `${v ?? 0}%` }} /></span>
    <span className={s.text} style={{ minWidth: `${chars}ch` }}>{v == null ? '–' : text ?? `${Math.round(v)}%`}</span>
  </span>;
}
