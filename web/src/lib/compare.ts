// Gallery groups and the compare table: an image's value for some fields, the values present in order,
// and the images by value.
import { queryClient } from '../api/queries';
import type { components } from '../api/schema';
import type { Card } from '../api/types';
import { num } from './format';

/** How an image was made: the fields every library has, with their own way of showing a value (fieldValue). */
export const AXES: [string, string][] = [['prompt', 'prompt'], ['model', 'model'], ['lora', 'LoRA'], ['lora_strength', 'LoRA strength'], ['cfg', 'CFG'], ['steps', 'steps'],
  ['seed', 'seed'], ['sampler', 'sampler'], ['scheduler', 'scheduler'], ['dims', 'dimensions']];
export const MAX_AXES = 3;

type Attr = components['schemas']['Attribute'];
const attrs = () => queryClient.getQueryData<{ attributes: Attr[] }>(['attributes'])?.attributes ?? [];
const custom = (a: string) => !AXES.some(([v]) => v === a);

/** The size a picture was generated at ("832×1216"): an image a later pass enlarged is described as its original; null: not known. */
export const sizeMade = (it: { width?: number | null; height?: number | null; made_size?: number[] | null }): string | null =>
  it.made_size ? `${it.made_size[0]}×${it.made_size[1]}` : it.width && it.height ? `${it.width}×${it.height}` : null;

/** The fields to compare, group and stack by: those above, then the attributes whose value a card carries (those
 *  people give, and those the app gives: Enhanced) that are axes (Settings), each where the user shows it. */
export function axes(): [string, string][] {
  const all = attrs(), on = (id: string) => all.find(a => a.id === id)?.show.axis ?? true;
  return [...AXES.filter(([v]) => on(v)), ...all.filter(a => a.show.axis && (a.settable || a.valued) && custom(a.id)).map(a => [a.id, a.label] as [string, string])];
}

const fieldLabel = (a: string) => (axes().find(([v]) => v === a) || AXES.find(([v]) => v === a) || [a, attrs().find(x => x.id === a)?.label ?? a])[1];
export const axisLabel = (a: string | string[]) => Array.isArray(a) ? a.map(fieldLabel).join(' + ') : fieldLabel(a);

const promptName = (hash: string, alias?: string | null) => `#${hash.slice(0, 8)}${alias ? ' ' + alias : ''}`;
/** An image's own prompt, where 'prompt' is the prompt it is arranged by: with similar prompts shown as one
 *  (Settings > Gallery > Prompts), its group's. Stacks tell images apart by this one. */
export const EXACT_PROMPT = 'prompt_exact';
export const exact = (fields: string[]) => fields.map(f => f === 'prompt' ? EXACT_PROMPT : f);

export function fieldValue(it: Card, a: string): string {
  if (custom(a) && a !== EXACT_PROMPT) {  // an attribute people give: its value on the card
    const v = it.attrs?.[a]?.value;
    return Array.isArray(v) ? v.join(' + ') || 'none' : v == null || v === '' ? 'none' : num(v as number);
  }
  if (a === 'prompt' && it.prompt_group) return `${promptName(it.prompt_group.hash, it.prompt_group.alias)} +${it.prompt_group.prompts - 1} similar`;
  if (a === 'prompt' || a === EXACT_PROMPT) return it.prompt_hash ? promptName(it.prompt_hash, it.prompt_alias) : 'no prompt';
  if (a === 'model') return it.model_alias || it.model || 'NA';
  if (a === 'lora') return it.loras.map(l => l.alias || l.name).join(' + ') || 'no LoRA';
  if (a === 'lora_strength') return it.loras.map(l => `${l.alias || l.name} ${l.strength == null ? '?' : num(l.strength)}`).join(' + ') || 'no LoRA';
  if (a === 'dims') return sizeMade(it) ?? 'NA';
  return num((it as unknown as Record<string, unknown>)[a]);
}

/** One field's value, or several fields' joined: each combination is one value. */
export const valueOf = (it: Card, a: string | string[]) => Array.isArray(a) ? a.map(f => fieldValue(it, f)).join(' · ') : fieldValue(it, a);

const numeric = (a: string) => ['cfg', 'steps', 'seed'].includes(a) || ['number', 'rating'].includes(attrs().find(x => x.id === a)?.type ?? '');  // dimensions sort as text with numbers: 512×512 < 1024×1024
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
