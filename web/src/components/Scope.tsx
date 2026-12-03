// Which images a window acts on: this one, the selection, or everything shown in the gallery.
import { Group, Radio } from '@mantine/core';
import { get, query } from '../api/client';
import { filterQuery, focusOf, ui } from '../store/ui';
import { toast } from './notify';

export type Scope = 'one' | 'sel' | 'all';

export function scopes(sel: number, total: number, inGallery: boolean): [Scope, string, number][] {
  const out: [Scope, string, number][] = [['one', 'This image', 1]];
  if (sel > 1) out.push(['sel', `Selected (${sel})`, sel]);
  if (inGallery && total > Math.max(1, sel)) out.push(['all', `All shown (${total})`, total]);
  return out;
}

/** The image ids for a scope; everything shown is asked of the server (all pages, up to 1000). */
export async function scopeIds(scope: Scope, one: number, sel: number[]): Promise<number[]> {
  if (scope === 'one') return [one];
  if (scope === 'sel') return sel;
  const u = ui(), focus = focusOf(u);
  const r = await get<{ ids: number[]; usable: number }>('/api/images/ids?' + query({ ...filterQuery(u), focus: focus || '', sort: u.sort }));
  if (r.usable > r.ids.length) toast(`The first ${r.ids.length} of ${r.usable}`);
  return r.ids;
}

export function ScopePicker({ value, onChange, options }: { value: Scope; onChange: (s: Scope) => void; options: [Scope, string, number][] }) {
  if (options.length < 2) return null;
  return <Radio.Group value={value} onChange={v => onChange(v as Scope)} label="Images" labelProps={{ c: "dimmed", fw: 400, fz: 13 }}>
    <Group gap="md" mt={4}>{options.map(([v, label]) => <Radio key={v} value={v} label={label} />)}</Group>
  </Radio.Group>;
}
