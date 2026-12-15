// A filter picked by searching: an input that lists the recent values when focused and the matches as you type
// (prefix matches first, then the rest, ten at most), with the picked values as pills under it.
// Click (or Enter) replaces the picked values with that one; Ctrl+click (Ctrl+Enter) adds it; Shift+click
// (Shift+Enter) adds it and keeps the list open, to pick several in a row. × on a pill drops it.
// On a touch screen (no Ctrl) a tap adds, and a tap on a pill drops it.
// Enter takes the first option, which is the one named exactly when there is one: typing a value whole is enough.
// typed: a filter that takes what is typed as it is (numbers and ranges): the text is offered first, matched or not.
import { useEffect, useRef, useState } from 'react';
import { Combobox, TextInput, Tooltip, useCombobox } from '@mantine/core';
import { isTouch } from '../phone';
import { count, exact } from '../../lib/format';
import { rank } from '../../lib/match';
import { FilterHead, type MatchMode } from './FilterHead';
import s from './PickFilter.module.css';

export interface PickOption { value: string; label?: string; count?: number }

const SHOWN = 10;
const TIP = 'Ctrl+click adds · Shift+click picks several';
const TYPED = '\u0000typed';  // the option that is the text typed

/** The options for a query, the closest first (lib/match.ts: the whole name, its start, a word's start, inside,
 *  the parts of a path as "out/dre", letters in order); in their own order among equals; SHOWN at most. Enter takes
 *  the first. */
export function rankOptions(options: PickOption[], q: string): PickOption[] {
  if (!q.trim()) return options.slice(0, SHOWN);
  const ranked: [number, number, PickOption][] = [];
  options.forEach((o, i) => {
    const r = Math.min(rank(q, o.label ?? o.value, true) ?? 9, o.label != null ? rank(q, o.value, true) ?? 9 : 9);
    if (r < 9) ranked.push([r, i, o]);
  });
  return ranked.sort((a, b) => a[0] - b[0] || a[1] - b[1]).slice(0, SHOWN).map(x => x[2]);
}

export interface PickFilterProps {
  label: string;
  picked: string[];
  onChange: (picked: string[]) => void;
  options: PickOption[];           // what can be picked for the current query (the parent fetches; recent ones when q is empty)
  onQuery?: (q: string) => void;   // the text typed, for the parent to fetch matches
  labelOf?: (v: string) => string; // how a picked value reads on its pill
  placeholder?: string;
  children?: React.ReactNode;      // under the pills (a note)
  typed?: (q: string) => string[] | null;  // the text typed as values to pick ("2-8, 100" -> two), or null: not one
  mode?: MatchMode;                // something an image has several of: any of the picked values, or all of them
  onMode?: (m: MatchMode) => void;
}

export function PickFilter({ label, picked, onChange, options, onQuery, labelOf = v => v, placeholder = 'Search', children, typed, mode, onMode }: PickFilterProps) {
  const [q, setQ] = useState('');
  const add = useRef(false), keep = useRef(false);  // the modifiers of the click or Enter that picks: Ctrl adds, Shift adds and stays open
  const combo = useCombobox({ onDropdownClose: () => { combo.resetSelectedOption(); } });
  useEffect(() => { onQuery?.(q); }, [q]);  // eslint-disable-line react-hooks/exhaustive-deps
  const mine = q.trim() && typed ? typed(q) : null;  // the text itself, as values
  const ranked = rankOptions(options, q);
  const listed = mine?.length === 1 && ranked.some(o => o.value === mine[0]);  // the text is a value listed: that one, with its count
  const shown = [...(mine?.length && !listed ? [{ value: TYPED, label: mine.join(', ') }] : []), ...ranked];
  // something typed: the first option is the one Enter takes (shown as such), as the matches come in
  const first = q.trim() ? shown[0]?.value ?? '' : '';
  useEffect(() => { if (first) combo.selectFirstOption(); else combo.resetSelectedOption(); }, [first]);  // eslint-disable-line react-hooks/exhaustive-deps
  const modifiers = (e: { ctrlKey: boolean; metaKey: boolean; shiftKey: boolean }) => {
    keep.current = e.shiftKey; add.current = e.ctrlKey || e.metaKey || e.shiftKey || isTouch();
  };
  const take = (v: string) => {
    const vs = v === TYPED ? mine ?? [] : [v];
    if (!add.current) onChange(vs);
    else if (vs.length === 1 && picked.includes(vs[0])) onChange(picked.filter(x => x !== vs[0]));  // added again: taken out
    else onChange([...picked, ...vs.filter(x => !picked.includes(x))]);
    if (keep.current && v !== TYPED) return;  // Shift: more to pick from the same list
    setQ(''); combo.closeDropdown();
  };
  return <section className={s.root}>
    <FilterHead label={label} onClear={picked.length ? () => onChange([]) : undefined} mode={mode} onMode={onMode} />
    {/* the tooltip on a plain wrapper: on the target itself it would replace the combobox's key handling */}
    <Tooltip label={TIP} openDelay={600} position="top-start"><div>
    <Combobox store={combo} onOptionSubmit={take} withinPortal={false} keepMounted={false}>
      <Combobox.Target>
        <TextInput size="xs" placeholder={placeholder} value={q} aria-label={`Search ${label.toLowerCase()}`} autoComplete="off"
          onChange={e => { setQ(e.currentTarget.value); combo.openDropdown(); }}
          onFocus={() => combo.openDropdown()} onClick={() => combo.openDropdown()} onBlur={() => combo.closeDropdown()}
          onKeyDown={e => { modifiers(e); if (e.key === 'Escape') { setQ(''); combo.closeDropdown(); } }} />
      </Combobox.Target>
      <Combobox.Dropdown className={s.drop}>
        <Combobox.Options>
          {shown.length ? shown.map(o => <Combobox.Option key={o.value} value={o.value} className={s.opt} data-on={picked.includes(o.value) || undefined}
            onMouseDown={e => { e.preventDefault(); modifiers(e); }} onTouchStart={() => { add.current = true; keep.current = false; }}>
            <span className={s.optText}>{o.label ?? o.value}</span>{o.value === TYPED ? <small className={s.n}>as typed</small> : o.count != null && <small className={s.n} title={exact(o.count)}>{count(o.count)}</small>}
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
