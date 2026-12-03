// Several lines that grow with their text: prompts (in the code font).
import { Textarea, type TextareaProps } from '@mantine/core';
import s from './atoms.module.css';

export function TextArea({ onChange, ...p }: Omit<TextareaProps, 'onChange'> & { onChange: (v: string) => void }) {
  return <Textarea autosize spellCheck={false} classNames={{ input: s.mono }} {...p} onChange={e => onChange(e.currentTarget.value)} />;
}
