// The Explore tab: models at Civitai and Hugging Face, browsed like the gallery. A site, a search and its filters
// in the toolbar; cards with a picture (or the name, where the site has none); a card opens the model (ModelDialog).
import { useEffect, useRef, useState } from 'react';
import { Group, Text } from '../../ui';
import { errorText } from '../../api/client';
import { ask as confirm, Button, Dropdown, Notice, Segmented, Tag, TextField, Toggle, ToolbarField, toast, usePhone } from '../../ui';
import { TabView } from '../../ui/templates';
import { queryClient } from '../../api/queries';
import { count, identify, saveNsfw, useDownloads, useExploreState, useIdentify, useModels, useOptions, type Ask, type Card } from './api';
import { Downloads } from './Downloads';
import { ModelDialog } from './ModelDialog';
import s from './Explore.module.css';

/** The models here, identified at a site: root starts it, and sees how far it is. */
function Identify({ source }: { source: string }) {
  const { data: st } = useIdentify(source, true);
  const was = useRef(false);
  useEffect(() => {  // it finished: the cards say what was found
    if (was.current && st && !st.running) { queryClient.invalidateQueries({ queryKey: ['explore-models'] }); toast(st.error || `${st.found} of ${st.total} identified`); }
    was.current = !!st?.running;
  }, [st]);
  const start = async () => {
    if (!await confirm({ title: 'Identify your models?', action: 'Identify',
      message: 'ComfyShelf reads every file in the models folder and asks Civitai which model each file is. Only a fingerprint of each file is sent. Reading large files takes a few minutes.' })) return;
    identify(source).catch(e => toast(errorText(e)));
  };
  return <Button size="compact-sm" onClick={start} loading={st?.running} title={st?.running ? `${st.done} of ${st.total}` : 'Ask Civitai'}>Identify</Button>;
}

function ModelCard({ m, onOpen }: { m: Card; onOpen: () => void }) {
  const [gone, setGone] = useState(false);  // the site's picture did not load: the name instead
  const pic = m.preview && !gone;
  return <button type="button" className={s.card} onClick={onOpen} title={m.file ?? m.name} disabled={!m.id}>
    <span className={s.pic} data-empty={!pic || undefined}>
      {pic ? <img src={m.preview!} alt="" loading="lazy" referrerPolicy="no-referrer" onError={() => setGone(true)} /> : <span className={s.noPic}>{m.name}</span>}
      {m.type && <span className={s.kind}>{m.type}</span>}
      {m.note && <span className={s.note}><Tag tone={m.note === 'Update' ? 'warn' : undefined}>{m.note}</Tag></span>}
    </span>
    <span className={s.name}>{m.name}</span>
    <span className={s.sub}>{[m.base, m.version ?? m.creator].filter(Boolean).join(' · ')}<span className={s.gap} />{m.downloads ? `↓ ${count(m.downloads)}` : ''}</span>
  </button>;
}

/** More models: a click; and, while the button shows without scrolling, on its own, until the models fill the screen. */
function MoreButton({ more, busy }: { more: () => void; busy: boolean }) {
  const el = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    if (busy || !el.current) return;
    let list: Element | null = el.current.parentElement;  // what scrolls the models
    while (list && !/(auto|scroll)/.test(getComputedStyle(list).overflowY)) list = list.parentElement;
    const bottom = list ? list.getBoundingClientRect().bottom : window.innerHeight;
    if ((list ?? document.scrollingElement)!.scrollTop === 0 && el.current.getBoundingClientRect().top < bottom) more();
  });
  return <Button ref={el} onClick={more} loading={busy}>More</Button>;
}

export function ExploreView() {
  const { data: opt, error: optError } = useOptions();
  const phone = usePhone();
  // kept while the app is open (and the search and filters across visits): another tab and back finds it all as it was
  const { ask, typed, open } = useExploreState(), keep = useExploreState(x => x.set);
  const setAsk = (f: (a: Ask) => Ask) => keep({ ask: f(useExploreState.getState().ask) });
  const setTyped = (v: string) => keep({ typed: v }), setOpen = (c: Card | null) => keep({ open: c });
  const site = opt?.sites.find(x => x.id === ask.source) ?? opt?.sites[0];
  useEffect(() => {  // the first site, at first, or when the one kept is no longer offered (its filters with it)
    if (opt?.sites[0] && !opt.sites.some(x => x.id === ask.source)) keep({ ask: { ...useExploreState.getState().ask, source: opt.sites[0].id, type: '', base: '', sort: '', period: '' } });
  }, [opt, ask.source, keep]);
  const nsfw = !!opt?.adult && ask.nsfw;  // the switch counts only where the setting allows it
  const models = useModels({ ...ask, nsfw }, !!ask.source);
  const downloads = useDownloads(!!opt?.can_download);
  const set = (p: Partial<Ask>) => setAsk(a => ({ ...a, ...p }));
  const items = models.data?.pages.flatMap(p => p.items) ?? [];
  const pick = (data: { value: string; label: string }[], value: string, onChange: (v: string) => void, label: string, w = 150) =>
    data.length > 0 && <Dropdown size="xs" w={w} aria-label={label} value={value || data[0].value} onChange={v => onChange(v ?? '')} data={data} />;
  if (optError) return <TabView tools={<Text size="sm">Explore</Text>}><Notice>{errorText(optError)}</Notice></TabView>;
  return <TabView keep="explore" tools={<>
    {opt && opt.sites.length > 1 && <Segmented size={phone ? 'xs' : 'sm'} value={site?.id ?? ''} onChange={v => set({ source: v, type: '', base: '', sort: '', period: '' })}
      data={opt.sites.map(x => [x.id, x.label] as [string, string])} />}
    <form onSubmit={e => { e.preventDefault(); set({ q: typed.trim() }); }} className={s.search}>
      <TextField size="xs" type="search" data-find="explore" placeholder="Search models" aria-label="Search models" value={typed} onChange={v => { setTyped(v); if (!v) set({ q: '' }); }} />
    </form>
    {site && pick(site.types, ask.type, v => set({ type: v }), 'Kind', 140)}
    {site && site.bases.length > 0 && <Dropdown size="xs" w={150} aria-label="Base model" searchable value={ask.base} onChange={v => set({ base: v ?? '' })}
      data={[{ value: '', label: 'Any base' }, ...site.bases.map(b => ({ value: b, label: b }))]} />}
    {site && pick(site.sorts, ask.sort, v => set({ sort: v }), 'Sort')}
    {site && !ask.q && pick(site.periods, ask.period || 'Month', v => set({ period: v }), 'Period', 120)}
    {opt?.adult && <ToolbarField label="NSFW"><Toggle label="NSFW" checked={ask.nsfw} onChange={v => { saveNsfw(v); set({ nsfw: v }); }} /></ToolbarField>}
    <span className={s.gap} />
    {site?.identify && opt?.can_identify && <Identify source={site.id} />}
    {opt?.can_download && <Downloads list={downloads.data ?? []} />}
  </>}>
    {models.error ? <Notice>{errorText(models.error)}</Notice>
      : models.isLoading ? <Text c="dimmed">Loading…</Text>
        : items.length === 0 ? <Text c="dimmed">No models match.</Text>
          : <>
            <div className={s.grid}>{items.map(m => <ModelCard key={`${m.source}:${m.id}:${m.file ?? ""}`} m={m} onOpen={() => setOpen(m)} />)}</div>
            {models.hasNextPage && <Group justify="center" my="lg"><MoreButton more={() => models.fetchNextPage()} busy={models.isFetchingNextPage} /></Group>}
          </>}
    {open && <ModelDialog card={open} base={ask.base} nsfw={nsfw} site={opt?.sites.find(x => x.id === open.source)?.label ?? ''} canDownload={!!opt?.can_download} downloads={downloads.data ?? []} examples={!!opt?.sites.find(x => x.id === open.source)?.examples} onClose={() => setOpen(null)} />}
  </TabView>;
}
