// Choosing videos or pictures of the gallery, for whatever window asks (picking.ts): newest first, searched like the gallery.
import { useState } from 'react';
import { useImages } from '../../api/queries';
import type { Card } from '../../api/types';
import { Button, Clickable, Dialog, Group, Hint, Segmented, TextField, useDebouncedValue } from '../../ui';
import { usePicking } from './picking';
import s from './Picker.module.css';

type Kind = 'videos' | 'images' | 'all';

export function Picker() {
  const req = usePicking(x => x.request);
  const [kind, setKind] = useState<Kind>('videos');
  const [q, setQ] = useState('');
  const [query] = useDebouncedValue(q, 250);
  const [picked, setPicked] = useState<Card[]>([]);
  const shown = req && req.kind !== 'all' ? req.kind : kind;
  const list = useImages({ kind: shown, q: query, sort: 'made', desc: true, limit: 120 }, !!req);
  if (!req) return null;
  const close = () => { setPicked([]); req.done([]); };
  const toggle = (it: Card) => {
    if (!req.many) { setPicked([]); return req.done([it]); }
    setPicked(p => (p.some(x => x.id === it.id) ? p.filter(x => x.id !== it.id) : req.most && p.length >= req.most ? p : [...p, it]));
  };
  const items = list.data?.items ?? [];
  return <Dialog opened onClose={close} title={req.title} size={900} onTop>
    <Group justify="space-between" mb="sm">
      {req.kind === 'all'
        ? <Segmented<Kind> data={[['videos', 'Videos'], ['images', 'Pictures']]} value={kind} onChange={setKind} />
        : <span />}
      <TextField placeholder="Search" aria-label="Search" value={q} onChange={setQ} w={260} />
    </Group>
    <div className={s.grid}>
      {items.map(c => {
        const n = picked.findIndex(x => x.id === c.id);
        return <Clickable key={c.id} className={s.item} data-picked={n >= 0 || undefined} aria-pressed={n >= 0} onClick={() => toggle(c)} title={c.path.split('/').pop()}>
          <img src={c.thumb} alt="" loading="lazy" />
          {n >= 0 && <span className={s.order}>{n + 1}</span>}
        </Clickable>;
      })}
    </div>
    {!items.length && <Hint>{list.isFetching ? 'Loading…' : 'Nothing here.'}</Hint>}
    {req.many && <Group justify="space-between" mt="sm">
      <Hint>{picked.length ? `${picked.length} chosen, placed in this order` : req.most ? `Choose up to ${req.most}` : 'Choose one or more'}</Hint>
      <Group gap="xs">
        <Button tone="quiet" onClick={close}>Cancel</Button>
        <Button tone="primary" disabled={!picked.length} onClick={() => { const all = picked; setPicked([]); req.done(all); }}>Add</Button>
      </Group>
    </Group>}
  </Dialog>;
}
