// Free text with suggestions as you type (aliases): unlike a Dropdown, any text is fine.
import { forwardRef } from 'react';
import { Autocomplete, type AutocompleteProps } from '@mantine/core';

export const Suggest = forwardRef<HTMLInputElement, AutocompleteProps>(function Suggest(p, ref) {
  return <Autocomplete ref={ref} limit={30} autoComplete="off" {...p} />;
});
