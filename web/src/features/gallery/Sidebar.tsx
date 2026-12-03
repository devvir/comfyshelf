// The sidebar: search, and per field its values to filter by (prompts first), picked like files.
import { useEffect, useMemo, useState } from 'react';
import { SegmentedControl, TextInput, Tooltip } from '@mantine/core';
import { useDebouncedCallback } from '@mantine/hooks';
import { useFacets, usePref } from '../../api/queries';
import type { Facets } from '../../api/types';
import { filterQuery, useUi } from '../../store/ui';
import { session } from '../../store/session';
import { toast } from '../../components/notify';
import { seedsOk, tidySeeds } from '../../lib/seeds';
import { FilterEntry } from './FilterItems';
import { clearSel } from './selection';
import s from './Sidebar.module.css';

export const FIELDS: [keyof Facets, string][] = [['stars', 'Stars'], ['model', 'Model'], ['lora', 'LoRA'], ['steps', 'Steps (S)'], ['cfg', 'CFG'],
  ['sampler', 'Sampler'], ['scheduler', 'Scheduler'], ['seed', 'Seed (Z)']];
export const LABELS: Record<string, string> = Object.fromEntries([['prompt', 'Prompt'], ...FIELDS]);
const SHORT: Record<string, number> = { model: 6, lora: 6, sampler: 6, scheduler: 6, seed: 6 };  // as the server sends them

function Search() {
  const q = useUi(u => u.q), set = useUi(u => u.set);
  const [v, setV] = useState(q);
  useEffect(() => setV(q), [q]);
  const apply = useDebouncedCallback((x: string) => set({ q: x.trim() }), 300);
  return <TextInput placeholder="Search prompt, path or #hash" value={v} onChange={e => { setV(e.currentTarget.value); apply(e.currentTarget.value); }} />;
}

function SeedSpec() {
  const seeds = useUi(u => u.seeds), set = useUi(u => u.set);
  const [v, setV] = useState(seeds);
  useEffect(() => setV(seeds), [seeds]);
  const apply = useDebouncedCallback((x: string) => set({ seeds: tidySeeds(x) }), 300);
  const ok = seedsOk(v);
  return <TextInput size="xs" mt={6} placeholder="2-8,100,2300-2400" title="Seeds and ranges" value={v} error={!ok}
    onChange={e => { const x = e.currentTarget.value; setV(x); if (seedsOk(x)) apply(x); }} />;
}

function Section({ k, F }: { k: string; F: Facets }) {
  const f = (F as unknown as Record<string, { items: any[]; total: number }>)[k] || { items: [], total: 0 };
  const starsby = useUi(u => u.starsby), set = useUi(u => u.set);
  const limit = usePref<number>('sidebar_prompts') ?? 10;
  const sc = F.scores;
  const short = k === 'prompt' ? limit : SHORT[k];
  return (
    <section>
      <h3 className={s.h}>
        {LABELS[k]}
        {k === 'prompt' && F.unnamed > 0 && <button className={s.todo} title="Prompts without an alias" onClick={() => session().set({ list: { key: 'prompt', unnamed: true } })}>{F.unnamed} unnamed</button>}
        {k === 'stars' && <SegmentedControl size="xs" value={starsby} onChange={v => set({ starsby: v as typeof starsby })}
          data={[{ value: '', label: 'all' }, { value: 'me', label: 'mine' }, { value: 'auto', label: 'auto' }]} className={s.seg} />}
        <span className={s.sp} />
        <button className={s.clear} onClick={() => { clearSel(k); if (k === 'seed') set({ seeds: '' }); }}>clear</button>
      </h3>
      <div className={k === 'prompt' ? s.plist : s.chips} data-list={k}>
        {f.items.length ? f.items.map(o => <FilterEntry key={String(o.value)} k={k} o={o} />) : <small className="muted">nothing yet</small>}
      </div>
      {k === 'stars' && sc && (sc.status || sc.done < sc.of) &&
        <Tooltip label={sc.status || 'Automatic scores'}><small className={`${s.note} muted`}>{sc.status.startsWith('error') ? 'Scoring failed' : sc.status ? 'Scorer loading…' : `Scored ${sc.done}/${sc.of}`}</small></Tooltip>}
      {k === 'seed' ? <SeedSpec /> : short != null && f.total > short &&
        <button className={s.more} onClick={() => session().set({ list: { key: k, unnamed: false } })}>All {f.total}, search...</button>}
    </section>
  );
}

export function Sidebar() {
  const u = useUi();
  const filters = useMemo(() => filterQuery(u), [u.f, u.q, u.meta, u.starsby, u.seeds]);
  const { data: F } = useFacets(filters);

  // a picked value without images left (deleted, renamed elsewhere) would only give an empty gallery: drop it
  useEffect(() => {
    if (!F) return;
    const pruned: string[] = [], f = { ...u.f };
    for (const [k, vals] of Object.entries(u.f)) {
      const facet = (F as unknown as Record<string, { items: any[] }>)[k];
      if (!facet) continue;
      const have = new Set(facet.items.flatMap((o: any) => [o, ...(o.children || [])]).map((o: any) => String(o.value)));
      const keep = vals.filter(v => have.has(String(v)));
      if (keep.length < vals.length) { pruned.push(LABELS[k]); if (keep.length) f[k] = keep; else delete f[k]; }
    }
    if (pruned.length) { u.set({ f }); toast(`${pruned.join(', ')} filter updated: nothing left in it`); }
  }, [F]);  // eslint-disable-line react-hooks/exhaustive-deps

  if (!F) return <aside className={s.side} />;
  return (
    <aside className={s.side}>
      <Search />
      <Section k="prompt" F={F} />
      {FIELDS.map(([k]) => <Section key={k} k={k} F={F} />)}
      <h3 className={s.h}>Images</h3>
      <div className={s.chips}>
        {([['with', 'with metadata'], ['without', 'without'], ['', 'all']] as const).map(([v, l]) =>
          <button key={v} className={s.metaChip} data-on={u.meta === v || undefined} onClick={() => u.set({ meta: v })}>{l}</button>)}
      </div>
      <p className={`${s.note} muted`}>{F.counts.total || 0} images, {F.counts.with_meta || 0} with metadata{F.counts.missing ? `, ${F.counts.missing} missing` : ''}</p>
    </aside>
  );
}
