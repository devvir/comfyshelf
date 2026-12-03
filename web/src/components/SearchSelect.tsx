// A dropdown you can type in to filter. Clicking or tabbing into it selects its text, so typing replaces
// the shown value at once (the list stays whole until something is typed); Enter takes the first match.
import { Select, type SelectProps } from '@mantine/core';

const selectAll = (el: HTMLInputElement) => requestAnimationFrame(() => el.select());

export function SearchSelect(p: SelectProps) {
  return <Select selectFirstOptionOnChange {...p} searchable
    onFocus={e => { selectAll(e.currentTarget); p.onFocus?.(e); }}
    onClick={e => { selectAll(e.currentTarget as HTMLInputElement); p.onClick?.(e); }} />;
}
