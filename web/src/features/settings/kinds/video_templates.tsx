// The Convert to video menu's entries (prefs convert.menu.entries): each a template that makes a video from one
// picture, with the name the menu shows and the description shown on hovering it. Put in order by dragging; Add
// lists every template that fits, ours and yours, read again each time the page opens (api/convert/candidates).
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../../../api/client';
import { Dropdown, IconButton, SortHandle, TextArea, TextField, useSortable } from '../../../ui';
import type { VideoTemplate } from '../../convert/menu';
import type { KindDef } from '../kind';
import s from './video_templates.module.css';

function Entries({ v, setV, save, off }: { v: VideoTemplate[]; setV: (v: VideoTemplate[]) => void; save: (v: VideoTemplate[]) => void; off: boolean }) {
  const found = useQuery({ queryKey: ['convert-candidates'], queryFn: () => ok(client.GET('/api/convert/candidates')), staleTime: 0, gcTime: 0 });
  const titles = new Map((found.data ?? []).map(c => [c.path, c.title]));
  const commit = (x: VideoTemplate[]) => { setV(x); if (x.every(e => e.name.trim())) save(x); };
  const edit = (i: number, to: Partial<VideoTemplate>) => setV(v.map((e, j) => j === i ? { ...e, ...to } : e));
  const order = useSortable(v.map(e => e.path), ids => commit(ids.map(id => v.find(e => e.path === id)!)));
  const free = (found.data ?? []).filter(c => !v.some(e => e.path === c.path));
  return <div className={s.list}>
    {order.ids.map(id => { const i = v.findIndex(e => e.path === id), e = v[i]; return e && <div key={id} className={s.entry} {...order.row(id)}>
      <SortHandle {...order.handle(id, `Move ${e.name}`)} />
      <div className={s.fields}>
        <TextField value={e.name} aria-label="Name" placeholder="Name" disabled={off} onChange={x => edit(i, { name: x })} onBlur={() => commit(v)} />
        <TextArea value={e.description} aria-label="Description" placeholder="Shown on hover" minRows={2} maxRows={6} disabled={off}
          onChange={x => edit(i, { description: x })} onBlur={() => commit(v)} />
        <small className={titles.has(e.path) || found.isLoading ? s.template : s.gone}>
          {titles.get(e.path) ?? (found.isLoading ? '' : 'Template not found')}</small>
      </div>
      <IconButton icon="close" label={`Remove ${e.name}`} disabled={off} onClick={() => commit(v.filter((_, j) => j !== i))} />
    </div>; })}
    {!v.length && <small className={s.template}>No entries. The menu is hidden.</small>}
    <Dropdown value={null} placeholder={found.isLoading ? 'Finding templates...' : free.length ? 'Add a template' : 'No other templates fit'}
      disabled={off || !free.length} searchable aria-label="Add a template"
      data={free.map(c => ({ value: c.path, label: `${c.title} · ${c.group}` }))}
      onChange={path => { const c = free.find(x => x.path === path); if (c) commit([...v, { path: c.path, name: c.title.slice(0, 60), description: c.description.slice(0, 800) }]); }} />
  </div>;
}

export const kind: KindDef = {
  id: 'video_templates', local: (_p, v) => v,
  shown: (_p, v) => (v as VideoTemplate[]).map(e => e.name).join(', ') || 'none',
  Field: ({ v, setV, save, off }) => <Entries v={v} setV={setV} save={x => save(x)} off={off} />,
};
