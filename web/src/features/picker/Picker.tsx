// Choosing videos or pictures of the gallery, for whatever window asks (picking.ts): newest first, searched like the gallery.
import { useRef, useState } from 'react';
import { client, ok } from '../../api/client';
import { useImages } from '../../api/queries';
import type { Card } from '../../api/types';
import { isVideo } from '../../lib/format';
import { Button, Clickable, Dialog, Group, Hint, Segmented, TextField, toastError, useDebouncedValue } from '../../ui';
import { useLookOnly } from '../access/AccessGate';
import { ACCEPT, addOne } from '../adding/adding';
import { usePicking } from './picking';
import s from './Picker.module.css';

type Kind = 'videos' | 'images' | 'all';

export function Picker() {
  const req = usePicking(x => x.request);
  const [kind, setKind] = useState<Kind>('videos');
  const [q, setQ] = useState('');
  const [query] = useDebouncedValue(q, 250);
  const [picked, setPicked] = useState<Card[]>([]);
  const input = useRef<HTMLInputElement>(null), look = useLookOnly();
  const [adding, setAdding] = useState(0);  // files of the device being added to the gallery
  const shown = req && req.kind !== 'all' ? req.kind : kind;
  const list = useImages({ kind: shown, q: query, sort: 'made', desc: true, limit: 120 }, !!req);
  if (!req) return null;
  const close = () => { setPicked([]); req.done([]); };
  const toggle = (it: Card) => {
    if (!req.many) { setPicked([]); return req.done([it]); }
    setPicked(p => (p.some(x => x.id === it.id) ? p.filter(x => x.id !== it.id) : req.most && p.length >= req.most ? p : [...p, it]));
  };
  // Files of the device: each is added to the gallery (as its Add files does), then chosen like any file there. One
  // that is not of the kind asked for, or is refused, is said; the others are taken.
  const fromDevice = async (files: File[]) => {
    if (!files.length) return;
    const wanted = (c: Card) => shown === (isVideo(c.path) ? 'videos' : 'images') || req.kind === 'all';
    const got: Card[] = [];
    setAdding(files.length);
    for (const f of req.many ? files : files.slice(0, 1)) {
      try {
        const c = await ok(client.GET('/api/images/{iid}', { params: { path: { iid: await addOne(f) } } }));
        if (wanted(c)) got.push(c); else toastError(new Error(`${f.name} was added to the gallery. It is not a ${shown === 'videos' ? 'video' : 'picture'}, so it was not chosen.`));
      } catch (e) { toastError(e); }
    }
    setAdding(0);
    void list.refetch();
    if (!got.length || usePicking.getState().request !== req) return;  // (the window was closed meanwhile: only added)
    if (!req.many) { setPicked([]); return req.done([got[0]]); }
    setPicked(p => { const all = [...p, ...got.filter(c => !p.some(x => x.id === c.id))]; return req.most ? all.slice(0, req.most) : all; });
  };
  const accept = ACCEPT.split(',').filter(t => req.kind === 'all' || (req.kind === 'videos') === (t.startsWith('video/') || t === '.mkv' || t === '.mov')).join(',');
  const items = list.data?.items ?? [];
  return <Dialog opened onClose={close} title={req.title} size={900} onTop>
    <Group justify="space-between" mb="sm">
      {req.kind === 'all'
        ? <Segmented<Kind> data={[['videos', 'Videos'], ['images', 'Pictures']]} value={kind} onChange={setKind} />
        : <span />}
      <Group gap="xs">
        {!look && <Button size="compact-sm" loading={adding > 0} onClick={() => input.current?.click()}>From your device...</Button>}
        <input ref={input} type="file" multiple={req.many} hidden accept={accept} aria-label="Files from your device"
          onChange={e => { const files = [...(e.target.files ?? [])]; e.target.value = ''; void fromDevice(files); }} />
        <TextField placeholder="Search" aria-label="Search" value={q} onChange={setQ} w={260} />
      </Group>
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
