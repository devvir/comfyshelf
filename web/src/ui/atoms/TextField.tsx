// One line of text. onCommit: called when you leave it or press Enter, for a value that is kept as typed. onEnter:
// called at Enter alone, for what does something (sign in, add, send): leaving a field never does that.
import { TextInput, type TextInputProps } from '@mantine/core';

export interface TextFieldProps extends Omit<TextInputProps, 'onChange'> {
  onChange?: (v: string) => void;
  onCommit?: (v: string) => void;
  onEnter?: (v: string) => void;
}

export function TextField({ onChange, onCommit, onEnter, value, ...p }: TextFieldProps) {
  return <TextInput autoComplete="off" spellCheck={false} {...p} value={value} onChange={e => onChange?.(e.currentTarget.value)}
    onBlur={e => { onCommit?.(String(value ?? '')); p.onBlur?.(e); }}
    onKeyDown={e => { if (e.key === 'Enter') { onCommit?.(String(value ?? '')); onEnter?.(String(value ?? '')); } p.onKeyDown?.(e); }} />;
}
