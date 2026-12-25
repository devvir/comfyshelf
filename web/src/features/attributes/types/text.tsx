// Text: values picked by searching. The sidebar's most recent values show when nothing is typed, the server's
// matches otherwise. An attribute whose filter also takes ranges (a number's narrowing value: seeds) gets a field
// for them under it.
import { useEffect, useState } from 'react';
import { useDebouncedCallback } from '../../../ui';
import { useFacetValues } from '../../../api/queries';
import { Suggest } from '../../../ui';
import type { FacetItem } from '../../../api/types';
import { num } from '../../../lib/format';
import { seedsOk, spansOk, tidySeeds } from '../../../lib/seeds';
import { setParam, useParam, useUi } from '../../../store/ui';
import { PickFilter, TextField, type MatchMode, type PickOption } from '../../../ui';
import { setSel } from '../selection';
import type { EditorProps, FilterProps, TypeUI } from '../ui';

const NONE: string[] = [];
const WHOLE = ['(none)', '(any)'];  // app/attributes/columns.py: with_none

/** Values and ranges typed into a filter, kept in the address under a name: whole numbers ("2-8,100": seeds) or,
 * with decimal, any numbers ("0.2, 0-0.3"). */
export function Ranges({ name, decimal, label }: { name: string; decimal?: boolean; label?: string }) {
  const saved = useParam(name);
  const [v, setV] = useState(saved);
  useEffect(() => setV(saved), [saved]);
  const fine = decimal ? spansOk : seedsOk;
  const apply = useDebouncedCallback((x: string) => setParam(name, tidySeeds(x)), 300);
  return <TextField size="xs" mt={decimal ? 0 : 6} placeholder={decimal ? '0.2, 0-0.3' : '2-8,100,2300-2400'} title="Values and ranges" aria-label={label} value={v} error={!fine(v)}
    onChange={x => { setV(x); if (fine(x)) apply(x); }} />;
}

/** Numbers and ranges typed in a number's search ("2-8, 100", "5..7.5"), each one a pick; null: not that. */
const ONE = /^-?\d*\.?\d+(\s*(-|\.\.|to)\s*-?\d*\.?\d+)?$/;
export const numbersTyped = (q: string) => {
  const parts = q.split(',').map(x => x.trim()).filter(Boolean);
  return parts.length && parts.every(p => ONE.test(p)) ? parts.map(p => p.replace(/\s+/g, '').replace('to', '..')) : null;
};

/** A filter's any/all switch, for an attribute an image has several of (its mode param): the value in the address
 * and how to change it. Nothing for any other. */
export function useMatch(a: FilterProps['a']): { mode?: MatchMode; onMode?: (m: MatchMode) => void } {
  const p = a.params.find(x => x.mode);
  const now = useParam(p?.name ?? '', String(p?.default ?? 'any'));
  return p ? { mode: now === 'all' ? 'all' : 'any', onMode: m => setParam(p.name, m) } : {};
}

export function Searched({ a, facet }: FilterProps) {
  const picked = useUi(u => u.f[a.key]) ?? NONE;
  const [q, setQ] = useState('');
  const { data } = useFacetValues(a.key, q, false);
  // the images with no value, or with any (the server's first two): searched by their names, with the values found
  const whole = (facet.items as FacetItem[]).filter(o => WHOLE.includes(String(o.value)));
  const items = (q ? [...whole.filter(o => String(o.label).toLowerCase().includes(q.trim().toLowerCase())), ...data?.items ?? []] : facet.items) as FacetItem[];
  const options: PickOption[] = items.map(o => ({ value: String(o.value), label: o.label || num(o.value), count: o.count }));
  const names = new Map(options.map(o => [o.value, o.label!]));
  const ranges = a.params.find(p => p.narrows);
  // a number whose search takes values and ranges as typed: ranges kept before in a box of their own become picks
  const old = useParam(ranges?.name ?? '');
  useEffect(() => {
    if (!a.spans || !ranges || !old) return;
    setSel(a.key, [...picked, ...old.split(',').map(x => x.trim()).filter(x => x && !picked.includes(x))]);
    setParam(ranges.name, '');
  }, [a.spans, ranges, old]);  // eslint-disable-line react-hooks/exhaustive-deps
  const match = useMatch(a);
  return <PickFilter label={a.label} picked={picked} onChange={v => setSel(a.key, v)} options={options} onQuery={setQ} labelOf={v => names.get(v) ?? v}
    typed={a.spans ? numbersTyped : undefined} {...match}>
    {ranges && !a.spans && <Ranges name={ranges.name} />}
  </PickFilter>;
}

export function OneText({ a, value, onChange, known, size, placeholder, className }: EditorProps) {
  return <Suggest size={size} className={className} placeholder={placeholder ?? String(a.options.default ?? '')} value={String(value ?? '')} onChange={onChange}
    data={known.filter(v => v !== a.options.default)} aria-label={a.label} />;
}

export const ui: TypeUI = { type: 'text', Filter: Searched, Editor: OneText };
