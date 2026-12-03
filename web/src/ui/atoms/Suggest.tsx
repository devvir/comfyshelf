// Free text with suggestions as you type (aliases): unlike a Dropdown, any text is fine. onCommit: Enter, with
// the final text: a suggestion highlighted with the arrows is taken first, so one Enter picks and saves it.
import { forwardRef, useRef } from 'react';
import { Autocomplete, type AutocompleteProps } from '@mantine/core';

export interface SuggestProps extends Omit<AutocompleteProps, 'onChange'> {
  onChange: (v: string) => void;
  onCommit?: (v: string) => void;
}

export const Suggest = forwardRef<HTMLInputElement, SuggestProps>(function Suggest({ onChange, onCommit, ...p }, ref) {
  const latest = useRef(p.value ?? '');
  latest.current = p.value ?? '';
  return <Autocomplete ref={ref} limit={30} autoComplete="off" {...p}
    onChange={v => { latest.current = v; onChange(v); }}
    onKeyDown={e => {
      p.onKeyDown?.(e);
      // the list takes a highlighted suggestion on this same Enter (in its own handler, which may run after this one)
      if (e.key === 'Enter' && onCommit) setTimeout(() => onCommit(latest.current));
    }} />;
});
