// A list to pick one from. searchable: type to filter; clicking or tabbing in selects the text, so typing
// replaces it at once (the list stays whole until something is typed) and Enter takes the first match.
// auto: a first entry for "none of these: the automatic choice" (its value is ''). The current value is
// always listed, even when it isn't among the options (a file ComfyUI no longer has).
// The list opens at least as wide as the field, and wider when an entry is longer (up to most of the window): a
// name is read whole. An entry too long even for that, and the chosen one in the field, say their full name on hover.
// clearable: an × empties it (the value is then ''), for a field that may have no value.
// A closed list holds only its chosen entry: the others are made as it opens. (Every entry of every list used to be
// built at each render, open or not: a canvas with a few model lists of a thousand files took seconds per click.)
// A list longer than MANY shows its first MANY and says how many more there are: typing narrows it (it is then
// always searchable).
// onChange may return a promise: the new value shows at once, with a spinner, until it is done (pending.ts).
import { useMemo, useState } from 'react';
import { Loader, Select, type ComboboxData, type ComboboxItem, type OptionsFilter, type SelectProps } from '@mantine/core';
import { isTouch } from '../phone';
import { usePending } from './pending';
import s from './Dropdown.module.css';

const AUTO = '\u0000auto';  // Mantine needs a non-empty value for the auto entry
const selectAll = (el: HTMLInputElement) => requestAnimationFrame(() => el.select());

export interface DropdownProps extends Omit<SelectProps, 'value' | 'onChange' | 'data'> {
  value: string | null;
  onChange: (v: string) => unknown;
  data: ComboboxData;
  auto?: string;   // the label of the '' entry
  busy?: boolean;  // still applying (a spinner; no other choice meanwhile)
}

const labelOf = (data: ComboboxData, v: string | null): string | undefined => {
  for (const o of data as any[]) {
    if (typeof o === 'string') { if (o === v) return o; } else if ('group' in o) { const l = labelOf(o.items, v); if (l) return l; } else if (o.value === v) return o.label ?? o.value;
  }
  return undefined;
};

const has = (data: ComboboxData, v: string): boolean => (data as any[]).some(o =>
  typeof o === 'string' ? o === v : 'group' in o ? has(o.items, v) : o.value === v);

// Each value once (the first of them): a list that names a value twice would stop the whole window (Mantine throws)
const once = (data: any[], seen = new Set<string>()): any[] => data.flatMap(o => {
  if (typeof o !== 'string' && 'group' in o) return [{ ...o, items: once(o.items, seen) }];
  const v = typeof o === 'string' ? o : o.value;
  if (seen.has(v)) return [];
  seen.add(v);
  return [o];
});

const MANY = 300, MORE = '\u0000more';
const size = (data: any[]): number => data.reduce((n, o) => n + (typeof o !== 'string' && 'group' in o ? size(o.items) : 1), 0);
/** The entries a search leaves, the first MANY of them, and a line saying how many more there are. */
const some: OptionsFilter = ({ options, search }) => {
  const q = search.trim().toLowerCase();
  let left = MANY, more = 0;
  const take = (o: ComboboxItem) => { if (q && !o.label.toLowerCase().includes(q)) return false; if (left > 0) { left--; return true; } more++; return false; };
  const out = (options as any[]).flatMap(o => 'group' in o ? (items => items.length ? [{ ...o, items }] : [])(o.items.filter(take)) : take(o) ? [o] : []);
  return more ? [...out, { value: MORE, label: `${more.toLocaleString()} more: type to narrow`, disabled: true }] : out;
};

export function Dropdown({ value: given, onChange, data, auto, searchable, busy: applying, ...p }: DropdownProps) {
  const { shown: value, busy, change } = usePending<string | null>(given, v => onChange(v ?? ''), applying);
  const [open, setOpen] = useState(false);
  const all = useMemo(() => once([...(auto != null ? [{ value: AUTO, label: auto }] : []), ...(data as any[]), ...(value && !has(data, value) ? [value] : [])]) as ComboboxData, [data, auto, value]);
  const many = useMemo(() => size(all as any[]) > MANY, [all]);
  const chosen = auto != null && !value ? AUTO : value;
  // closed: the chosen entry alone (its label shows in the field)
  const list = useMemo(() => open ? all : (chosen != null ? [{ value: chosen, label: labelOf(all, chosen) ?? chosen }] : []) as ComboboxData, [open, all, chosen]);
  const shown = chosen;
  // as tall as the list, up to most of the screen: a short default hides options below a scroll nobody sees (a phone)
  return <Select allowDeselect={false} title={labelOf(list, shown)} maxDropdownHeight="min(60vh, 480px)" {...p} data={list} value={shown} searchable={searchable || many} filter={many ? some : p.filter}
    onDropdownOpen={() => { setOpen(true); p.onDropdownOpen?.(); }} onDropdownClose={() => { setOpen(false); p.onDropdownClose?.(); }}
    disabled={p.disabled || busy} aria-busy={busy || undefined}
    rightSection={busy ? <Loader size={14} /> : p.rightSection}
    classNames={{ dropdown: s.list, option: s.option, ...(p.classNames as object) }}
    comboboxProps={{ position: 'bottom-start', ...p.comboboxProps }}
    renderOption={p.renderOption ?? (({ option, checked }) => <span className={s.name} data-on={checked || undefined} title={option.label}>{option.label}</span>)}
    // a finger on a short list is choosing, not typing: the keyboard stays away (it covered the list it was meant to
    // narrow, and resized the window under it). A list long enough to need narrowing still takes typing
    inputMode={isTouch() && !many ? 'none' : p.inputMode}
    selectFirstOptionOnChange={searchable || many}
    onChange={v => { if (v != null) change(v === AUTO ? '' : v); else if (p.clearable) change(''); }}
    onFocus={e => { if (searchable || many) selectAll(e.currentTarget); p.onFocus?.(e); }}
    onClick={e => { if (searchable || many) selectAll(e.currentTarget as HTMLInputElement); p.onClick?.(e); }} />;
}
