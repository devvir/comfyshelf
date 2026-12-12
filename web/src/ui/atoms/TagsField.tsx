// Several words at once (tags): typed or picked from suggestions, each removable. Text typed and not yet a tag is
// made one by Enter, Tab or a comma, and the field keeps the focus for the next; with nothing typed, Enter and Tab
// do what they do anywhere (accept the form, move on).
import { useState } from 'react';
import { TagsInput, type TagsInputProps } from '@mantine/core';

export function TagsField({ value, onChange, onKeyDown, ...p }: Omit<TagsInputProps, 'onChange' | 'value' | 'searchValue' | 'onSearchChange'> & { value: string[]; onChange: (v: string[]) => void }) {
  const [typed, setTyped] = useState('');
  const accept = () => {
    const word = typed.trim();
    setTyped('');
    if (word && !value.some(v => v.toLowerCase() === word.toLowerCase())) onChange([...value, word]);
  };
  return <TagsInput clearable splitChars={[',']} acceptValueOnBlur limit={30} {...p} value={value} onChange={onChange}
    searchValue={typed} onSearchChange={setTyped}
    onKeyDownCapture={e => {  // before the list of suggestions and any window around the field see the key
      if ((e.key !== 'Enter' && e.key !== 'Tab') || e.shiftKey || e.ctrlKey || e.metaKey || e.altKey || e.nativeEvent.isComposing || !typed.trim()) return;
      if (e.key === 'Enter' && (e.target as HTMLElement).getAttribute('aria-activedescendant')) return;  // a suggestion is picked with the arrows: Enter takes that one
      e.preventDefault(); e.stopPropagation();
      accept();
    }}
    onKeyDown={onKeyDown} />;
}
