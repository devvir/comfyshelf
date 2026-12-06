// The Explore tab: models at Civitai and Hugging Face, browsed like the gallery. A site, a search and its filters
// in the toolbar; cards with a picture (or the name, where the site has none); a card opens the model (ModelDialog).
import { useEffect, useState } from 'react';
import { Group, Text } from '@mantine/core';
import { errorText } from '../../api/client';
import { Button, Dropdown, Notice, Segmented, TextField, usePhone } from '../../ui';
import { TabView } from '../../ui/templates';
import { count, useDownloads, useModels, useOptions, type Ask, type Card } from './api';
import { Downloads } from './Downloads';
import { ModelDialog } from './ModelDialog';
import s from './Explore.module.css';

function ModelCard({ m, onOpen }: { m: Card; onOpen: () => void }) {
  const [gone, setGone] = useState(false);  // the site's picture did not load: the name instead
  const pic = m.preview && !gone;
  return <button type="button" className={s.card} onClick={onOpen} title={m.name}>
    <span className={s.pic} data-empty={!pic || undefined}>
      {pic ? <img src={m.preview!} alt="" loading="lazy" referrerPolicy="no-referrer" onError={() => setGone(true)} /> : <span className={s.noPic}>{m.name}</span>}
      {m.type && <span className={s.kind}>{m.type}</span>}
    </span>
    <span className={s.name}>{m.name}</span>
    <span className={s.sub}>{[m.base, m.creator].filter(Boolean).join(' · ')}<span className={s.gap} />{m.downloads ? `↓ ${count(m.downloads)}` : ''}</span>
  </button>;
}

export function ExploreView() {
  const { data: opt, error: optError } = useOptions();
  const phone = usePhone();
  const [ask, setAsk] = useState<Ask>({ source: '', q: '', type: '', base: '', sort: '', period: '' });
  const [typed, setTyped] = useState('');
  const [open, setOpen] = useState<Card | null>(null);
  const site = opt?.sites.find(x => x.id === ask.source) ?? opt?.sites[0];
  useEffect(() => { if (opt && !ask.source && opt.sites[0]) setAsk(a => ({ ...a, source: opt.sites[0].id })); }, [opt, ask.source]);
  const models = useModels(ask, !!ask.source);
  const downloads = useDownloads(!!opt?.can_download);
  const set = (p: Partial<Ask>) => setAsk(a => ({ ...a, ...p }));
  const items = models.data?.pages.flatMap(p => p.items) ?? [];
  const pick = (data: { value: string; label: string }[], value: string, onChange: (v: string) => void, label: string, w = 150) =>
    data.length > 0 && <Dropdown size="xs" w={w} aria-label={label} value={value || data[0].value} onChange={v => onChange(v ?? '')} data={data} />;
  if (optError) return <TabView tools={<Text size="sm">Explore</Text>}><Notice>{errorText(optError)}</Notice></TabView>;
  return <TabView tools={<>
    {opt && opt.sites.length > 1 && <Segmented size={phone ? 'xs' : 'sm'} value={site?.id ?? ''} onChange={v => set({ source: v, type: '', base: '', sort: '', period: '' })}
      data={opt.sites.map(x => [x.id, x.label] as [string, string])} />}
    <form onSubmit={e => { e.preventDefault(); set({ q: typed.trim() }); }} className={s.search}>
      <TextField size="xs" type="search" placeholder="Search models" aria-label="Search models" value={typed} onChange={v => { setTyped(v); if (!v) set({ q: '' }); }} />
    </form>
    {site && pick(site.types, ask.type, v => set({ type: v }), 'Kind', 140)}
    {site && site.bases.length > 0 && <Dropdown size="xs" w={150} aria-label="Base model" searchable value={ask.base} onChange={v => set({ base: v ?? '' })}
      data={[{ value: '', label: 'Any base' }, ...site.bases.map(b => ({ value: b, label: b }))]} />}
    {site && pick(site.sorts, ask.sort, v => set({ sort: v }), 'Sort')}
    {site && !ask.q && pick(site.periods, ask.period || 'Month', v => set({ period: v }), 'Period', 120)}
    <span className={s.gap} />
    {opt?.can_download && <Downloads list={downloads.data ?? []} />}
  </>}>
    {models.error ? <Notice>{errorText(models.error)}</Notice>
      : models.isLoading ? <Text c="dimmed">Loading…</Text>
        : items.length === 0 ? <Text c="dimmed">No models match.</Text>
          : <>
            <div className={s.grid}>{items.map(m => <ModelCard key={`${m.source}:${m.id}`} m={m} onOpen={() => setOpen(m)} />)}</div>
            <Group justify="center" my="lg">
              {models.hasNextPage ? <Button onClick={() => models.fetchNextPage()} loading={models.isFetchingNextPage}>More</Button> : <Text size="sm" c="dimmed">That is all.</Text>}
            </Group>
          </>}
    {open && <ModelDialog card={open} site={opt?.sites.find(x => x.id === open.source)?.label ?? ''} canDownload={!!opt?.can_download} downloads={downloads.data ?? []} examples={!!opt?.sites.find(x => x.id === open.source)?.examples} onClose={() => setOpen(null)} />}
  </TabView>;
}
