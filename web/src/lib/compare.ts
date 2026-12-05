// Gallery groups and the compare table: an image's value for some fields, the values present in order,
// and the images by value.
import type { Card } from '../api/types';
import { num } from './format';

export const AXES: [string, string][] = [['prompt', 'prompt'], ['model', 'model'], ['lora', 'LoRA'], ['lora_strength', 'LoRA strength'], ['cfg', 'CFG'], ['steps', 'steps'],
  ['seed', 'seed'], ['sampler', 'sampler'], ['scheduler', 'scheduler'], ['dims', 'dimensions']];
export const MAX_AXES = 3;

const fieldLabel = (a: string) => (AXES.find(([v]) => v === a) || [a, a])[1];
export const axisLabel = (a: string | string[]) => Array.isArray(a) ? a.map(fieldLabel).join(' + ') : fieldLabel(a);

export function fieldValue(it: Card, a: string): string {
  if (a === 'prompt') return it.prompt_hash ? `#${it.prompt_hash.slice(0, 8)}${it.prompt_alias ? ' ' + it.prompt_alias : ''}` : 'no prompt';
  if (a === 'model') return it.model_alias || it.model || 'NA';
  if (a === 'lora') return it.loras.map(l => l.alias || l.name).join(' + ') || 'no LoRA';
  if (a === 'lora_strength') return it.loras.map(l => `${l.alias || l.name} ${l.strength == null ? '?' : num(l.strength)}`).join(' + ') || 'no LoRA';
  if (a === 'dims') return it.width && it.height ? `${it.width}×${it.height}` : 'NA';
  return num((it as unknown as Record<string, unknown>)[a]);
}

/** One field's value, or several fields' joined: each combination is one value. */
export const valueOf = (it: Card, a: string | string[]) => Array.isArray(a) ? a.map(f => fieldValue(it, f)).join(' · ') : fieldValue(it, a);

const numeric = (a: string) => ['cfg', 'steps', 'seed'].includes(a);  // dimensions sort as text with numbers: 512×512 < 1024×1024
const cmpField = (a: string, p: string, q: string) => numeric(a) ? parseFloat(p) - parseFloat(q)
  : p.localeCompare(q, undefined, { sensitivity: 'base', numeric: true });

/** The values present, sorted by the first field, then the second... */
export function distinct(items: Card[], a: string | string[]): string[] {
  const fs = Array.isArray(a) ? a : [a], seen = new Map<string, string[]>();
  for (const i of items) { const v = valueOf(i, a); if (!seen.has(v)) seen.set(v, fs.map(f => fieldValue(i, f))); }
  return [...seen].sort(([, p], [, q]) => { for (let k = 0; k < fs.length; k++) { const d = cmpField(fs[k], p[k], q[k]); if (d) return d; } return 0; })
    .map(([v]) => v);
}

/** The items by key, each looked at once (however many groups or cells). */
export function bucket<T>(items: T[], key: (i: T) => string): Map<string, T[]> {
  const m = new Map<string, T[]>();
  for (const i of items) { const k = key(i); const l = m.get(k); if (l) l.push(i); else m.set(k, [i]); }
  return m;
}

export const cellKey = (it: Card, x: string[], y: string[]) => valueOf(it, x) + '\u0000' + valueOf(it, y);
