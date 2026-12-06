// Text: values picked by searching. The sidebar's most recent values show when nothing is typed, the server's
// matches otherwise. An attribute whose filter also takes ranges (a number's narrowing value: seeds) gets a field
// for them under it.
import { useEffect, useState } from 'react';
import { useDebouncedCallback } from '@mantine/hooks';
import { useFacetValues } from '../../../api/queries';
import { Suggest } from '../../../ui';
import type { FacetItem } from '../../../api/types';
import { num } from '../../../lib/format';
import { seedsOk, tidySeeds } from '../../../lib/seeds';
import { setParam, useParam, useUi } from '../../../store/ui';
import { PickFilter, TextField, type PickOption } from '../../../ui';
import { setSel } from '../../gallery/selection';
import type { EditorProps, FilterProps, TypeUI } from '../ui';

const NONE: string[] = [];

function Ranges({ name }: { name: string }) {
  const saved = useParam(name);
  const [v, setV] = useState(saved);
  useEffect(() => setV(saved), [saved]);
  const apply = useDebouncedCallback((x: string) => setParam(name, tidySeeds(x)), 300);
  return <TextField size="xs" mt={6} placeholder="2-8,100,2300-2400" title="Values and ranges" value={v} error={!seedsOk(v)}
    onChange={x => { setV(x); if (seedsOk(x)) apply(x); }} />;
}

export function Searched({ a, facet }: FilterProps) {
  const picked = useUi(u => u.f[a.key]) ?? NONE;
  const [q, setQ] = useState('');
  const { data } = useFacetValues(a.key, q, false);
  const items = (q ? data?.items ?? [] : facet.items) as FacetItem[];
  const options: PickOption[] = items.map(o => ({ value: String(o.value), label: o.label || num(o.value), count: o.count }));
  const names = new Map(options.map(o => [o.value, o.label!]));
  const ranges = a.params.find(p => p.narrows);
  return <PickFilter label={a.label} picked={picked} onChange={v => setSel(a.key, v)} options={options} onQuery={setQ} labelOf={v => names.get(v) ?? v}>
    {ranges && <Ranges name={ranges.name} />}
  </PickFilter>;
}

export function OneText({ a, value, onChange, known, size, placeholder, className }: EditorProps) {
  return <Suggest size={size} className={className} placeholder={placeholder ?? String(a.options.default ?? '')} value={String(value ?? '')} onChange={onChange}
    data={known.filter(v => v !== a.options.default)} aria-label={a.label} />;
}

export const ui: TypeUI = { type: 'text', Filter: Searched, Editor: OneText };
