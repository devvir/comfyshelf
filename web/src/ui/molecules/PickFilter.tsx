// A filter picked by searching: an input that lists the recent values when focused and the matches as you type
// (prefix matches first, then the rest, ten at most), with the picked values as pills under it.
// Click (or Enter) replaces the picked values with that one; Ctrl+click (Ctrl+Enter) adds it. × on a pill drops it.
// On a touch screen (no Ctrl) a tap adds, and a tap on a pill drops it.
import { useEffect, useRef, useState } from 'react';
import { Combobox, TextInput, Tooltip, useCombobox } from '@mantine/core';
import { isTouch } from '../phone';
import s from './PickFilter.module.css';

export interface PickOption { value: string; label?: string; count?: number; queued?: number }

const SHOWN = 10;
const TIP = 'Ctrl+click adds';

/** The options for a query: those starting with it first, then those containing it; SHOWN at most. */
export function rankOptions(options: PickOption[], q: string): PickOption[] {
  const ql = q.trim().toLowerCase();
  if (!ql) return options.slice(0, SHOWN);
  const text = (o: PickOption) => (o.label ?? o.value).toLowerCase();
  const starts = options.filter(o => text(o).startsWith(ql)), within = options.filter(o => !text(o).startsWith(ql) && text(o).includes(ql));
  return [...starts, ...within].slice(0, SHOWN);
}

export interface PickFilterProps {
  label: string;
  picked: string[];
  onChange: (picked: string[]) => void;
  options: PickOption[];           // what can be picked for the current query (the parent fetches; recent ones when q is empty)
  onQuery?: (q: string) => void;   // the text typed, for the parent to fetch matches
  labelOf?: (v: string) => string; // how a picked value reads on its pill
  placeholder?: string;
  children?: React.ReactNode;      // under the pills (a seed range box, a note)
}

export function PickFilter({ label, picked, onChange, options, onQuery, labelOf = v => v, placeholder = 'Search', children }: PickFilterProps) {
  const [q, setQ] = useState('');
  const add = useRef(false);  // the modifier of the click or Enter that picks
  const combo = useCombobox({ onDropdownClose: () => { combo.resetSelectedOption(); } });
  useEffect(() => { onQuery?.(q); }, [q]);  // eslint-disable-line react-hooks/exhaustive-deps
  const shown = rankOptions(options, q);
  const take = (v: string) => {
    onChange(add.current ? (picked.includes(v) ? picked.filter(x => x !== v) : [...picked, v]) : [v]);
    setQ(''); combo.closeDropdown();
  };
  return <section className={s.root}>
    <h3 className={s.h}>{label}<span className={s.sp} />{picked.length > 0 && <button className={s.clear} onClick={() => onChange([])}>clear</button>}</h3>
    {/* the tooltip on a plain wrapper: on the target itself it would replace the combobox's key handling */}
    <Tooltip label={TIP} openDelay={600} position="top-start"><div>
    <Combobox store={combo} onOptionSubmit={take} withinPortal={false} keepMounted={false}>
      <Combobox.Target>
        <TextInput size="xs" placeholder={placeholder} value={q} aria-label={`Search ${label.toLowerCase()}`} autoComplete="off"
          onChange={e => { setQ(e.currentTarget.value); combo.openDropdown(); combo.updateSelectedOptionIndex(); }}
          onFocus={() => combo.openDropdown()} onClick={() => combo.openDropdown()} onBlur={() => combo.closeDropdown()}
          onKeyDown={e => { add.current = e.ctrlKey || e.metaKey || isTouch(); if (e.key === 'Escape') { setQ(''); combo.closeDropdown(); } }} />
      </Combobox.Target>
      <Combobox.Dropdown className={s.drop}>
        <Combobox.Options>
          {shown.length ? shown.map(o => <Combobox.Option key={o.value} value={o.value} className={s.opt} data-on={picked.includes(o.value) || undefined}
            onMouseDown={e => { add.current = e.ctrlKey || e.metaKey || isTouch(); }} onTouchStart={() => { add.current = true; }}>
            <span className={s.optText}>{o.label ?? o.value}</span>{o.count != null && <small className={s.n}>{o.count}{o.queued ? ` · ${o.queued} queued` : ''}</small>}
          </Combobox.Option>) : <Combobox.Empty>{q ? 'No match' : 'Nothing yet'}</Combobox.Empty>}
        </Combobox.Options>
      </Combobox.Dropdown>
    </Combobox>
    </div></Tooltip>
    {picked.length > 0 && <div className={s.pills}>
      {picked.map(v => <span key={v} className={s.pill} onClick={() => { if (isTouch()) onChange(picked.filter(x => x !== v)); }}><span className={s.pillText}>{labelOf(v)}</span>
        <button type="button" aria-label={`Remove ${labelOf(v)}`} onClick={() => onChange(picked.filter(x => x !== v))}>×</button></span>)}
    </div>}
    {children}
  </section>;
}
