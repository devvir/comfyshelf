// Something at work, on one line: what it is, how far along, and a mark for each thing worth knowing. Its background is
// its progress: a gradient that slides on as the work does. A click or a tap opens the rest under it.
import { Icon, type IconName, Tip } from '../atoms';
import s from './WorkCard.module.css';

/** One thing worth knowing, as an icon with its words on hover (the open card says them, and shows no marks). */
export interface Mark { icon: IconName; label: string; warn?: boolean }

export function WorkCard({ title, icon, progress, says, marks = [], open, onToggle, inner, children, ...rest }: {
  title: React.ReactNode;
  icon?: Mark;              // what kind of work it is
  progress: number | null;  // 0-100; null: at work, nobody can say how far
  says?: React.ReactNode;   // how far, in a few characters
  marks?: Mark[];
  open: boolean; onToggle: () => void;
  inner?: boolean;          // one of several in another card
  children: React.ReactNode;
} & Omit<React.HTMLAttributes<HTMLDivElement>, 'title'>) {
  const at = progress == null ? null : Math.max(0, Math.min(100, progress));
  const mark = (m: Mark) => <Tip key={m.label} label={m.label}><span className={s.mark} data-warn={m.warn || undefined} role="img" aria-label={m.label}><Icon name={m.icon} size={16} /></span></Tip>;
  return <div className={s.card} data-inner={inner || undefined} data-open={open || undefined} {...rest}>
    <div className={s.head} role="button" tabIndex={0} aria-expanded={open} aria-label={open ? 'Hide details' : 'Show details'} onClick={onToggle}
      onKeyDown={e => { if (e.target === e.currentTarget && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); onToggle(); } }}>
      <span className={s.track} role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={at == null ? undefined : Math.round(at)}>
        <span className={s.fill} data-unknown={at == null || undefined} style={at == null ? undefined : { transform: `translateX(${at - 100}%)` }} />
      </span>
      {icon && mark(icon)}
      <span className={s.title}>{title}</span>
      {!open && marks.map(mark)}
      <span className={s.says}>{says}</span>
      <span className={s.caret} aria-hidden>▾</span>
    </div>
    <div className={s.more} inert={!open}><div className={s.room}><div className={s.body}>{children}</div></div></div>
  </div>;
}
