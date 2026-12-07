// A rating: one chip per value, the highest first (types/choice.tsx); given as stars.
import { StarRating } from '../../../ui';
import { Chips } from './choice';
import type { EditorProps, TypeUI } from '../ui';

function Stars({ value, onChange }: EditorProps) {
  const n = typeof value === 'number' ? value : 0;
  return <StarRating value={n} predicted={0} onRate={k => onChange(k === n ? null : k)} />;
}

export const ui: TypeUI = { type: 'rating', Filter: Chips, Editor: Stars, text: v => (typeof v === 'number' && v ? '★'.repeat(v) : 'none') };
