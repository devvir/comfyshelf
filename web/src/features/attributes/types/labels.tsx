// Labels: picked by searching (types/text.tsx); given as pills, several to an image.
import { TagsField } from '../../../ui';
import { Searched } from './text';
import type { EditorProps, TypeUI } from '../ui';

function Pills({ a, value, onChange, known }: EditorProps) {
  return <TagsField value={Array.isArray(value) ? value.map(String) : []} onChange={onChange} data={known} aria-label={a.label} />;
}

export const ui: TypeUI = { type: 'labels', Filter: Searched, Editor: Pills };
