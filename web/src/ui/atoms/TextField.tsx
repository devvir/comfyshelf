// One line of text. onCommit: called when you leave it or press Enter. mono: for prompts, hashes, paths.
import { TextInput, type TextInputProps } from '@mantine/core';

export interface TextFieldProps extends Omit<TextInputProps, 'onChange'> {
  onChange?: (v: string) => void;
  onCommit?: (v: string) => void;
}

export function TextField({ onChange, onCommit, value, ...p }: TextFieldProps) {
  return <TextInput autoComplete="off" spellCheck={false} {...p} value={value} onChange={e => onChange?.(e.currentTarget.value)}
    onBlur={e => { onCommit?.(String(value ?? '')); p.onBlur?.(e); }}
    onKeyDown={e => { if (e.key === 'Enter') onCommit?.(String(value ?? '')); p.onKeyDown?.(e); }} />;
}
