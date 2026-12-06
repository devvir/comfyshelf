// A list to pick one from. searchable: type to filter; clicking or tabbing in selects the text, so typing
// replaces it at once (the list stays whole until something is typed) and Enter takes the first match.
// auto: a first entry for "none of these: the automatic choice" (its value is ''). The current value is
// always listed, even when it isn't among the options (a file ComfyUI no longer has).
// The list opens at least as wide as the field, and wider when an entry is longer (up to most of the window): a
// name is read whole. An entry too long even for that, and the chosen one in the field, say their full name on hover.
import { Select, type ComboboxData, type SelectProps } from '@mantine/core';
import s from './Dropdown.module.css';

const AUTO = '\u0000auto';  // Mantine needs a non-empty value for the auto entry
const selectAll = (el: HTMLInputElement) => requestAnimationFrame(() => el.select());

export interface DropdownProps extends Omit<SelectProps, 'value' | 'onChange' | 'data'> {
  value: string | null;
  onChange: (v: string) => void;
  data: ComboboxData;
  auto?: string;   // the label of the '' entry
}

const labelOf = (data: ComboboxData, v: string | null): string | undefined => {
  for (const o of data as any[]) {
    if (typeof o === 'string') { if (o === v) return o; } else if ('group' in o) { const l = labelOf(o.items, v); if (l) return l; } else if (o.value === v) return o.label ?? o.value;
  }
  return undefined;
};

const has = (data: ComboboxData, v: string): boolean => (data as any[]).some(o =>
  typeof o === 'string' ? o === v : 'group' in o ? has(o.items, v) : o.value === v);

export function Dropdown({ value, onChange, data, auto, searchable, ...p }: DropdownProps) {
  const list = [...(auto != null ? [{ value: AUTO, label: auto }] : []), ...(data as any[]), ...(value && !has(data, value) ? [value] : [])] as ComboboxData;
  const shown = auto != null && !value ? AUTO : value;
  return <Select allowDeselect={false} title={labelOf(list, shown)} {...p} data={list} value={shown} searchable={searchable}
    classNames={{ dropdown: s.list, option: s.option, ...(p.classNames as object) }}
    comboboxProps={{ position: 'bottom-start', ...p.comboboxProps }}
    renderOption={p.renderOption ?? (({ option, checked }) => <span className={s.name} data-on={checked || undefined} title={option.label}>{option.label}</span>)}
    selectFirstOptionOnChange={searchable}
    onChange={v => v != null && onChange(v === AUTO ? '' : v)}
    onFocus={e => { if (searchable) selectAll(e.currentTarget); p.onFocus?.(e); }}
    onClick={e => { if (searchable) selectAll(e.currentTarget as HTMLInputElement); p.onClick?.(e); }} />;
}
