// ComfyUI's workflow templates (the engine's, and the packs'): browsed by group, searched, opened on the canvas.
import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import { Clickable, Dialog, Hint, SectionTitle, TextField } from '../../ui';
import { openTemplate } from './actions';
import s from './Canvas.module.css';

interface Template { name: string; title?: string; description?: string; mediaType?: string; mediaSubtype?: string }
interface Group { title?: string; moduleName?: string; category?: string; templates?: Template[] }
interface Index { core: Group[]; packs: Record<string, string[]> }

const file = (path: string) => `/api/canvas/template?${new URLSearchParams({ path })}`;

export function Templates({ opened, onClose }: { opened: boolean; onClose: () => void }) {
  const { data, error } = useQuery({ queryKey: ['templates'], queryFn: () => ok(client.GET('/api/canvas/templates')) as Promise<unknown> as Promise<Index>,
    enabled: opened, staleTime: 600_000 });
  const [q, setQ] = useState('');
  const groups = useMemo(() => {
    const words = q.toLowerCase().split(/\s+/).filter(Boolean);
    const hit = (t: Template) => words.every(w => `${t.name} ${t.title ?? ''} ${t.description ?? ''}`.toLowerCase().includes(w));
    const core = (data?.core ?? []).map(g => ({ title: g.title || g.category || g.moduleName || '', items: (g.templates ?? []).filter(hit).map(t => ({ ...t, path: `${t.name}.json` })) }));
    const packs = Object.entries(data?.packs ?? {}).map(([pack, names]) => ({ title: pack,
      items: names.map(n => ({ name: n, title: n, path: `${pack}/${n}.json` } as Template & { path: string })).filter(hit) }));
    return [...core, ...packs].filter(g => g.items.length);
  }, [data, q]);
  const pick = (path: string, title?: string) => { onClose(); void openTemplate(path, title); };
  return <Dialog opened={opened} onClose={onClose} title="Templates" size="80%">
    <TextField data-autofocus placeholder="Search templates" value={q} onChange={setQ} w={360} />
    {error && <Hint tone="error">{String((error as Error).message)}</Hint>}
    {groups.map(g => <section key={g.title}>
      <SectionTitle>{g.title}</SectionTitle>
      <div className={s.templates}>{g.items.map(t => <Clickable key={t.path} className={s.template} onClick={() => pick(t.path, t.title)} title={t.description}>
        {t.mediaSubtype && t.mediaType !== 'audio' ? <img src={file(`${t.name}-1.${t.mediaSubtype}`)} alt="" loading="lazy" /> : <div className={s.noThumb} />}
        <b>{t.title || t.name}</b>
        {t.description && <Hint>{t.description}</Hint>}
      </Clickable>)}</div>
    </section>)}
    {data && !groups.length && <Hint mt="md">No templates{q ? ' match' : ''}</Hint>}
  </Dialog>;
}
