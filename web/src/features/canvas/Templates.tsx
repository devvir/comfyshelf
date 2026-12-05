// The templates window: ours (yours, ComfyShelf's: app/templates.py) and the engine's (ComfyUI's, its packs'),
// by group, most used first; searched, narrowed to what runs here (no paid API) and to a kind. Opening one puts it
// on the canvas; what it needs that's missing is offered right away (Missing.tsx).
import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import { Clickable, Dialog, Dropdown, Hint, SectionTitle, Segmented, Tag, TextField } from '../../ui';
import { openTemplate } from './actions';
import s from './Canvas.module.css';

/** A template as ComfyUI's index has it (ours: the same, with path and thumb). */
export interface Template {
  name: string; title?: string; description?: string; mediaType?: string; mediaSubtype?: string; tags?: string[];
  openSource?: boolean; size?: number; usage?: number; requiresCustomNodes?: string[]; path?: string; thumb?: string | null;
}
interface Group { title?: string; moduleName?: string; category?: string; templates?: Template[] }
interface Index { core: Group[]; packs: Record<string, string[]>; local: Group[] }
type Item = Template & { path: string; pic: string | null };
type Show = 'here' | 'all';

const file = (path: string) => `/api/canvas/template?${new URLSearchParams({ path })}`;
const gb = (n?: number) => n ? `${n >= 1e9 ? (n / 1e9).toFixed(1) + ' GB' : Math.max(1, Math.round(n / 1e6)) + ' MB'}` : '';

export const useTemplates = (on: boolean) => useQuery({ queryKey: ['templates'], enabled: on, staleTime: 600_000,
  queryFn: () => ok(client.GET('/api/canvas/templates')) as Promise<unknown> as Promise<Index> });

/** Every template, grouped: ours first, then ComfyUI's, then the packs'. */
export function groupsOf(data: Index | undefined): { title: string; items: Item[] }[] {
  const local = (data?.local ?? []).map(g => ({ title: g.title ?? '', items: (g.templates ?? []).map(t => ({ ...t, path: t.path!, pic: t.thumb ? file(t.thumb) : null })) }));
  const core = (data?.core ?? []).map(g => ({ title: g.title || g.category || g.moduleName || '',
    items: (g.templates ?? []).map(t => ({ ...t, path: `${t.name}.json`, pic: t.mediaSubtype && t.mediaType !== 'audio' ? file(`${t.name}-1.${t.mediaSubtype}`) : null }))
      .sort((a, b) => (b.usage ?? 0) - (a.usage ?? 0)) }));
  const packs = Object.entries(data?.packs ?? {}).map(([pack, names]) => ({ title: pack,
    items: names.map(n => ({ name: n, title: n, path: `${pack}/${n}.json`, pic: null } as Item)) }));
  return [...local, ...core, ...packs];
}

/** The kinds the templates are tagged with, most common first. */
const kindsOf = (groups: { items: Item[] }[]) => {
  const n = new Map<string, number>();
  for (const g of groups) for (const t of g.items) for (const k of t.tags ?? []) n.set(k, (n.get(k) ?? 0) + 1);
  return [...n].sort((a, b) => b[1] - a[1]).slice(0, 40).map(([k]) => k);
};

export function TemplateCard({ t, onPick }: { t: Item; onPick: (t: Item) => void }) {
  const [bad, setBad] = useState(false);
  return <Clickable className={s.template} onClick={() => onPick(t)} title={t.description}>
    {t.pic && !bad ? <img src={t.pic} alt="" loading="lazy" onError={() => setBad(true)} /> : <div className={s.noThumb} />}
    <b>{t.title || t.name}</b>
    {t.description && <Hint className={s.clamp}>{t.description}</Hint>}
    <span className={s.templateTags}>
      {t.openSource === false && <Tag tone="warn" title="Runs on a paid API">API</Tag>}
      {!!t.requiresCustomNodes?.length && <Tag title={t.requiresCustomNodes.join(', ')}>needs nodes</Tag>}
      {!!t.size && <Tag title="Size of the models to download, if you do not have them">{gb(t.size)}</Tag>}
    </span>
  </Clickable>;
}

export function Templates({ opened, onClose }: { opened: boolean; onClose: () => void }) {
  const { data, error } = useTemplates(opened);
  const [q, setQ] = useState(''), [show, setShow] = useState<Show>('here'), [kind, setKind] = useState<string | null>(null);
  const all = useMemo(() => groupsOf(data), [data]);
  const kinds = useMemo(() => kindsOf(all), [all]);
  const groups = useMemo(() => {
    const words = q.toLowerCase().split(/\s+/).filter(Boolean);
    const hit = (t: Item) => (show === 'all' || t.openSource !== false) && (!kind || t.tags?.includes(kind))
      && words.every(w => `${t.name} ${t.title ?? ''} ${t.description ?? ''} ${(t.tags ?? []).join(' ')}`.toLowerCase().includes(w));
    return all.map(g => ({ ...g, items: g.items.filter(hit) })).filter(g => g.items.length);
  }, [all, q, show, kind]);
  const pick = (t: Item) => { onClose(); void openTemplate(t.path, t.title); };
  return <Dialog opened={opened} onClose={onClose} title="Templates" size="80%">
    <div className={s.templateBar}>
      <TextField data-autofocus placeholder="Search templates" value={q} onChange={setQ} w={320} />
      <Segmented<Show> data={[['here', 'Runs here'], ['all', 'All']]} value={show} onChange={setShow} />
      <Dropdown w={200} data={kinds} value={kind} onChange={setKind} auto="Any kind" searchable aria-label="Kind" />
    </div>
    {error && <Hint tone="error">{String((error as Error).message)}</Hint>}
    {groups.map(g => <section key={g.title}>
      <SectionTitle>{g.title}</SectionTitle>
      <div className={s.templates}>{g.items.map(t => <TemplateCard key={t.path} t={t} onPick={pick} />)}</div>
    </section>)}
    {data && !groups.length && <Hint mt="md">No templates{q || kind ? ' match' : ''}</Hint>}
  </Dialog>;
}
