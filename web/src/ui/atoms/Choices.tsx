// A list to pick several from: each picked one is a pill with its own ×, and one × clears them all. The list stays
// open while picking, and a picked entry is ticked: clicking it again takes it out. A value that is not among the
// options (one the list no longer has) is still shown, so it can be removed. Esc closes the open list, and only the
// list: the window around the field stays, with what was picked.
import { useRef } from 'react';
import { MultiSelect, type MultiSelectProps } from '@mantine/core';
import s from './Dropdown.module.css';

export interface ChoicesProps extends Omit<MultiSelectProps, 'value' | 'onChange' | 'data'> {
  value: string[];
  onChange: (v: string[]) => void;
  data: { value: string; label: string }[];
}

export function Choices({ value, onChange, data, placeholder, onKeyDown, ...p }: ChoicesProps) {
  const known = new Set(data.map(o => o.value));
  const list = [...data.filter((o, i) => data.findIndex(x => x.value === o.value) === i), ...value.filter(v => !known.has(v)).map(v => ({ value: v, label: v }))];
  const open = useRef(false);
  return <MultiSelect clearable onDropdownOpen={() => { open.current = true; }} onDropdownClose={() => { open.current = false; }}
    onKeyDown={e => { if (e.key === 'Escape' && open.current) e.stopPropagation(); onKeyDown?.(e); }} maxDropdownHeight="min(60vh, 480px)" clearButtonProps={{ 'aria-label': 'Clear' }} {...p}
    placeholder={value.length ? undefined : placeholder} data={list} value={value} onChange={onChange}
    classNames={{ dropdown: s.list, option: s.option, ...(p.classNames as object) }}
    comboboxProps={{ position: 'bottom-start', ...p.comboboxProps }} />;
}
