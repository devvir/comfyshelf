// A rating: one chip per value, the highest first (types/choice.tsx).
import { Chips } from './choice';
import type { TypeUI } from '../ui';

export const ui: TypeUI = { type: 'rating', Filter: Chips };
