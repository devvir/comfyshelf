// The kinds of setting (prefs.py's S(..., kind)): each has a file in kinds/ exporting `kind` (a KindDef), found here
// by its file name. A new kind of field is one new file; a kind without one is a line of text.
import type { Pref } from '../../api/types';
import { OWN, type KindDef } from './kind';

export type { FieldProps, KindDef } from './kind';

const found = import.meta.glob<{ kind: KindDef }>('./kinds/*.tsx', { eager: true });
const KINDS = new Map(Object.values(found).flatMap(m => [m.kind.id].flat().map(id => [id, m.kind] as const)));

export const kindOf = (p: Pref): KindDef => KINDS.get(p.kind) ?? KINDS.get('text')!;
/** A setting that may be left as each image's own (its default is none): a model, a sampler, a number of steps. */
export const ownable = (p: Pref) => !!kindOf(p).own && (p.default == null || p.default === '');
export const shown = (p: Pref, v: any): string => ownable(p) && (v == null || v === '') ? OWN : kindOf(p).shown?.(p, v) ?? String(v);
export const local = (p: Pref, v: any) => { const k = kindOf(p); return k.local ? k.local(p, v) : shown(p, v); };
