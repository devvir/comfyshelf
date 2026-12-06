// Yes or no: two chips (types/choice.tsx); given with a checkbox.
import { Check } from '../../../ui';
import { Chips } from './choice';
import type { EditorProps, TypeUI } from '../ui';

function Flag({ a, value, onChange }: EditorProps) {
  return <Check label={a.label} checked={!!value} onChange={onChange} />;
}

export const ui: TypeUI = { type: 'flag', Filter: Chips, Editor: Flag, text: v => (v ? 'yes' : 'no') };
