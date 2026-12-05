// The sidebar: search, then the filters. Collections, tags, model, LoRA, sampler, scheduler, steps, CFG and seed are picked
// by searching (PickFilter); stars, auto enhance and metadata are short fixed lists.
import { useEffect, useMemo, useState } from 'react';
import { useDebouncedCallback } from '@mantine/hooks';
import { useFacetValues, useFacets, useLabels } from '../../api/queries';
import type { FacetItem, Facets } from '../../api/types';
import { num } from '../../lib/format';
import { filterQuery, ui, useUi } from '../../store/ui';
import { PickFilter, Segmented, TextField, Tip, toast, type PickOption } from '../../ui';
import { seedsOk, tidySeeds } from '../../lib/seeds';
import { Chip } from './FilterItems';
import { destroyImages } from './actions';
import { clearSel, setSel } from './selection';
import s from './Sidebar.module.css';

const NONE: string[] = [];
const LISTS: [keyof Facets, string][] = [['stars', 'Stars'], ['auto', 'Auto enhance']];
const SEARCHED: [keyof Facets, string][] = [['model', 'Model'], ['lora', 'LoRA'], ['sampler', 'Sampler'], ['scheduler', 'Scheduler'], ['steps', 'Steps'], ['cfg', 'CFG'], ['seed', 'Seed']];
export const FIELDS: [keyof Facets, string][] = [...LISTS, ...SEARCHED];
export const LABELS: Record<string, string> = Object.fromEntries([['prompt', 'Prompt'], ['coll', 'Collection'], ['tag', 'Tags'], ...FIELDS]);

function Search() {
  const q = useUi(u => u.q), set = useUi(u => u.set);
  const [v, setV] = useState(q);
  useEffect(() => setV(q), [q]);
  const apply = useDebouncedCallback((x: string) => set({ q: x.trim() }), 300);
  return <TextField placeholder="Search prompt, path or #hash" value={v} onChange={x => { setV(x); apply(x); }} />;
}

function SeedSpec() {
  const seeds = useUi(u => u.seeds), set = useUi(u => u.set);
  const [v, setV] = useState(seeds);
  useEffect(() => setV(seeds), [seeds]);
  const apply = useDebouncedCallback((x: string) => set({ seeds: tidySeeds(x) }), 300);
  const ok = seedsOk(v);
  return <TextField size="xs" mt={6} placeholder="2-8,100,2300-2400" title="Seeds and ranges" value={v} error={!ok}
    onChange={x => { setV(x); if (seedsOk(x)) apply(x); }} />;
}

/** A field picked by searching: the sidebar's recent values when nothing is typed, the server's matches otherwise. */
function Searched({ k, label, F }: { k: string; label: string; F: Facets }) {
  const picked = useUi(u => u.f[k]) ?? NONE;
  const [q, setQ] = useState('');
  const { data } = useFacetValues(k, q, false);
  const recent = ((F as unknown as Record<string, { items: FacetItem[] }>)[k]?.items ?? []);
  const items = (q ? data?.items ?? [] : recent) as FacetItem[];
  const options: PickOption[] = items.map(o => ({ value: String(o.value), label: o.label || num(o.value), count: o.count }));
  const names = new Map(options.map(o => [o.value, o.label!]));
  return <PickFilter label={label} picked={picked} onChange={v => setSel(k, v)} options={options} onQuery={setQ} labelOf={v => names.get(v) ?? v}>
    {k === 'seed' && <SeedSpec />}
  </PickFilter>;
}

/** Collections (with everything below each) and tags (all of them, or any: the switch is in the toolbar). */
function Labels() {
  const { data } = useLabels();
  const coll = useUi(u => u.f.coll) ?? NONE, tag = useUi(u => u.f.tag) ?? NONE;
  if (!data) return null;
  return <>
    <PickFilter label="Collection" picked={coll} onChange={v => setSel('coll', v)} options={data.collections.map(c => ({ value: c.name, count: c.n }))} />
    <PickFilter label="Tags" picked={tag} onChange={v => setSel('tag', v)} options={data.tags.map(t => ({ value: t.name, count: t.n }))} />
  </>;
}

const day = (d: Date) => d.toISOString().slice(0, 10);
const ago = (n: number) => { const d = new Date(); d.setDate(d.getDate() - n); return day(d); };

/** When the images were made: today, the last days, or any two days. */
function Made() {
  const made = useUi(u => u.made);
  const [lo, hi] = made ? made.split('..') : ['', ''];
  const set = (a: string, b: string) => ui().set({ made: a && b ? `${a}..${b}` : '' });
  const quick: [string, string][] = [['today', ago(0)], ['7 days', ago(6)], ['30 days', ago(29)]];
  return <section>
    <h3 className={s.h}>Made<span className={s.sp} />{made && <button className={s.clear} onClick={() => set('', '')}>clear</button>}</h3>
    <div className={s.chips}>
      {quick.map(([l, from]) => <button key={l} className={s.metaChip} data-on={lo === from && hi === ago(0) || undefined} onClick={() => set(from, ago(0))}>{l}</button>)}
    </div>
    <div className={s.dates}>
      <input type="date" className={s.date} aria-label="Made from" value={lo} max={hi || undefined} onChange={e => set(e.currentTarget.value, hi || e.currentTarget.value)} />
      <span className="muted">–</span>
      <input type="date" className={s.date} aria-label="Made to" value={hi} min={lo || undefined} onChange={e => set(lo || e.currentTarget.value, e.currentTarget.value)} />
    </div>
  </section>;
}

function Section({ k, F }: { k: string; F: Facets }) {
  const f = (F as unknown as Record<string, { items: any[]; total: number }>)[k] || { items: [], total: 0 };
  const starsby = useUi(u => u.starsby), set = useUi(u => u.set);
  const sc = F.scores;
  if (k === 'auto' && !f.items.length) return null;  // until automatic enhancement has decided something
  return (
    <section>
      <h3 className={s.h}>
        {LABELS[k]}
        {k === 'stars' && <Segmented size="xs" value={starsby} onChange={v => set({ starsby: v })} data={[['', 'all'], ['me', 'mine'], ['auto', 'auto']]} className={s.seg} />}
        <span className={s.sp} />
        <button className={s.clear} onClick={() => clearSel(k)}>clear</button>
      </h3>
      <div className={s.chips} data-list={k}>
        {f.items.length ? f.items.map(o => <Chip key={String(o.value)} k={k} o={o} />) : <small className="muted">nothing yet</small>}
      </div>
      {k === 'stars' && sc && (sc.status || sc.done < sc.of) &&
        <Tip label={sc.status || 'Automatic scores'}><small className={`${s.note} muted`}>{sc.status.startsWith('error') ? 'Scoring failed' : sc.status ? 'Scorer loading…' : `Scored ${sc.done}/${sc.of}`}</small></Tip>}
    </section>
  );
}

export function Sidebar() {
  const u = useUi();
  const filters = useMemo(() => filterQuery(u), [u.f, u.q, u.meta, u.starsby, u.seeds, u.tagmode, u.made]);  // eslint-disable-line react-hooks/exhaustive-deps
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
      <Labels />
      {LISTS.map(([k]) => <Section key={k} k={k} F={F} />)}
      {SEARCHED.map(([k, label]) => <Searched key={k} k={k} label={label} F={F} />)}
      <Made />
      <h3 className={s.h}>Images</h3>
      <div className={s.chips}>
        {([['with', 'with metadata'], ['without', 'without'], ['', 'all'], ['trash', 'trash']] as const).map(([v, l]) =>
          <button key={v} className={s.metaChip} data-on={u.meta === v || undefined} onClick={() => u.set({ meta: v })}>{l}{v === 'trash' && F.counts.trash ? ` ${F.counts.trash}` : ''}</button>)}
      </div>
      {u.meta === 'trash'
        ? <p className={`${s.note} muted`}>{F.counts.trash || 0} in the trash{F.counts.trash ? <> · <button className={s.clear} onClick={() => destroyImages([], true)}>empty trash</button></> : null}</p>
        : <p className={`${s.note} muted`}>{F.counts.total || 0} images, {F.counts.with_meta || 0} with metadata{F.counts.missing ? `, ${F.counts.missing} missing` : ''}</p>}
    </aside>
  );
}
