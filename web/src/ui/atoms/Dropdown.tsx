// A list to pick one from. searchable: type to filter; clicking or tabbing in selects the text, so typing
// replaces it at once (the list stays whole until something is typed) and Enter takes the first match.
// auto: a first entry for "none of these: the automatic choice" (its value is ''). The current value is
// always listed, even when it isn't among the options (a file ComfyUI no longer has).
import { Select, type ComboboxData, type SelectProps } from '@mantine/core';

const AUTO = '\u0000auto';  // Mantine needs a non-empty value for the auto entry
const selectAll = (el: HTMLInputElement) => requestAnimationFrame(() => el.select());

export interface DropdownProps extends Omit<SelectProps, 'value' | 'onChange' | 'data'> {
  value: string | null;
  onChange: (v: string) => void;
  data: ComboboxData;
  auto?: string;   // the label of the '' entry
}

const has = (data: ComboboxData, v: string): boolean => (data as any[]).some(o =>
  typeof o === 'string' ? o === v : 'group' in o ? has(o.items, v) : o.value === v);

export function Dropdown({ value, onChange, data, auto, searchable, ...p }: DropdownProps) {
  const list = [...(auto != null ? [{ value: AUTO, label: auto }] : []), ...(data as any[]), ...(value && !has(data, value) ? [value] : [])] as ComboboxData;
  const shown = auto != null && !value ? AUTO : value;
  return <Select allowDeselect={false} {...p} data={list} value={shown} searchable={searchable}
    selectFirstOptionOnChange={searchable}
    onChange={v => v != null && onChange(v === AUTO ? '' : v)}
    onFocus={e => { if (searchable) selectAll(e.currentTarget); p.onFocus?.(e); }}
    onClick={e => { if (searchable) selectAll(e.currentTarget as HTMLInputElement); p.onClick?.(e); }} />;
}
