// Labels: picked by searching (types/text.tsx); given as pills, several to an image.
import { TagsField } from '../../../ui';
import { Searched } from './text';
import type { EditorProps, TypeUI } from '../ui';

function Pills({ a, value, onChange, known, size, placeholder, className }: EditorProps) {
  const list = Array.isArray(value) ? value.map(String) : [];
  return <TagsField size={size} className={className} placeholder={list.length ? '' : placeholder} value={list} onChange={onChange} data={known} aria-label={a.label} />;
}

export const ui: TypeUI = { type: 'labels', Filter: Searched, Editor: Pills };
