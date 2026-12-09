import { kind as text } from './text';
import type { KindDef } from '../kind';

/** Several values typed on one line, with commas between them. */
export const kind: KindDef = { id: ['names', 'cuts'], Field: text.Field, shown: (_p, v) => (v as unknown[]).join(', ') };
