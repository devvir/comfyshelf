// What a list is sorted by, and which way: a criterion, and a direction button showing both arrows, the chosen one
// solid. One place for it, so every sorted list looks and behaves the same.
import { Dropdown, Group, Icon, Tip } from '../atoms';
import s from './SortControl.module.css';

export interface SortControlProps {
  value: string;
  options: { value: string; label: string }[];
  desc: boolean;
  onChange: (value: string) => void;
  onDirection: (desc: boolean) => void;
  width?: number;
  /** No direction yet (a list in its own order): the button is off. */
  directionless?: boolean;
  /** The criteria are picked from a menu the caller opens under the button (a list with headings and submenus),
   * instead of the plain list of options. */
  onPick?: (under: Element) => void;
}

export function SortControl({ value, options, desc, onChange, onDirection, width = 110, directionless, onPick }: SortControlProps) {
  const label = desc ? 'Descending' : 'Ascending';
  return <Group gap={2} wrap="nowrap">
    {onPick
      ? <button type="button" className={s.pick} style={{ width }} aria-label="Sort by" aria-haspopup="menu" onClick={e => onPick(e.currentTarget)}>
          <span>{options.find(o => o.value === value)?.label ?? value}</span><Icon name="down" size={12} />
        </button>
      : <Dropdown size="xs" w={width} aria-label="Sort by" value={value} data={options} onChange={v => v != null && onChange(v)} />}
    <Tip label={directionless ? 'Direction' : label}>
      <button type="button" className={s.dir} aria-label={`Sort direction: ${label}`} aria-pressed={desc} disabled={directionless}
        onClick={() => onDirection(!desc)}>
        <Icon name="up" size={14} stroke={!desc && !directionless ? 2.6 : 1.5} className={!desc && !directionless ? s.on : s.off} />
        <Icon name="down" size={14} stroke={desc && !directionless ? 2.6 : 1.5} className={desc && !directionless ? s.on : s.off} />
      </button>
    </Tip>
  </Group>;
}
