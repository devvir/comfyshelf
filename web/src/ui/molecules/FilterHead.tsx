// A filter's title row: its name; "clear" while something is picked; and, for a filter of something an image can
// have several of (tags, LoRAs), the switch between images with any of the picked values (||) and all of them (&).
// The switch keeps its place at the right, and "clear" shows to its left: nothing moves as values are picked.
import { Tip } from '../atoms';
import s from './FilterHead.module.css';

export type MatchMode = 'any' | 'all';

export interface FilterHeadProps {
  label: React.ReactNode;
  after?: React.ReactNode;              // beside the name (a note, a count)
  onClear?: () => void;                 // shown: "clear"
  mode?: MatchMode;                     // shown: the any/all switch
  onMode?: (m: MatchMode) => void;
  className?: string;
}

const MODES: [MatchMode, string, string][] = [['all', '&', 'All of them'], ['any', '||', 'Any of them']];

export function FilterHead({ label, after, onClear, mode, onMode, className }: FilterHeadProps) {
  return <h3 className={[s.h, className].filter(Boolean).join(' ')}>
    {label}{after}<span className={s.sp} />
    {onClear && <button type="button" className={s.clear} onClick={onClear}>clear</button>}
    {mode && onMode && <span className={s.mode} role="group" aria-label="Match">
      {MODES.map(([m, glyph, tip]) => <Tip key={m} label={tip}>
        <button type="button" aria-label={tip} aria-pressed={mode === m} data-on={mode === m || undefined} onClick={() => onMode(m)}>{glyph}</button>
      </Tip>)}
    </span>}
  </h3>;
}
