// A number: picked by searching, with ranges (types/text.tsx); given in a number field.
import { NumberField } from '../../../ui';
import { Searched } from './text';
import type { EditorProps, TypeUI } from '../ui';

function Num({ a, value, onChange }: EditorProps) {
  return <NumberField value={typeof value === 'number' ? value : undefined} min={a.options.min as number | undefined} max={a.options.max as number | undefined}
    onChange={v => onChange(v === '' ? null : v)} aria-label={a.label} />;
}

export const ui: TypeUI = { type: 'number', Filter: Searched, Editor: Num };
