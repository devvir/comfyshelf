// Choosing videos or pictures of the gallery, for whatever window asks (picking.ts): newest first, searched like the gallery.
import { useEffect, useRef, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { client, ok } from '../../api/client';
import { useImages } from '../../api/queries';
import type { Card as GalleryCard } from '../../api/types';
import { useEvent } from '../../lib/events';
import { kindOf } from '../../lib/format';
import { ask, Button, Clickable, Dialog, Group, Hint, IconButton, Segmented, TextField, toastError, useDebouncedValue } from '../../ui';
import { useLookOnly } from '../access/AccessGate';
import { ACCEPT, addOne } from '../adding/adding';
import { keepOwn } from '../adding/own';
import { kinds } from '../../lib/kinds';
import { usePicking } from './picking';
import s from './Picker.module.css';

type Kind = 'videos' | 'images' | 'all';

type Card = GalleryCard & { owned?: boolean };  // owned: one of the asking extension's own pictures

export function Picker() {
  const req = usePicking(x => x.request);
  const [chosen, setKind] = useState<Kind | null>(null), kind: Kind = chosen ?? req?.first ?? 'videos';  // (the one asked to open on, until another is chosen)
  const [q, setQ] = useState('');
  const [query] = useDebouncedValue(q, 250);
  const [picked, setPicked] = useState<Card[]>([]);
  const input = useRef<HTMLInputElement>(null), look = useLookOnly();
  const [adding, setAdding] = useState(0);  // files of the device being added to the gallery
  const shown = req && req.kind !== 'all' ? req.kind : kind;
  const own = req?.own ?? null, qc = useQueryClient();
  const [from, setFrom] = useState<'own' | 'gallery'>('own');  // which pictures are listed, for an extension with pictures of its own
  const mine = !!own && from === 'own';
  const list = useImages({ kind: shown, q: query, sort: 'made', desc: true, limit: 120 }, !!req && !mine);
  const owned = useQuery({ queryKey: ['owned', own?.id], enabled: !!own, queryFn: async () => (await ok(client.GET('/api/owned/{owner}', { params: { path: { owner: own!.id } } }))) as Card[] });
  const [taking, setTaking] = useState(false);
  useEvent('owned.changed', () => { if (own) void qc.invalidateQueries({ queryKey: ['owned', own.id] }); });  // one made by a job, or kept in another tab
  // it opens on the extension's own pictures when there are some, else on the gallery: an empty list is no place to start
  const opened = useRef<unknown>(null);
  useEffect(() => {
    if (!req || !own || opened.current === req || !owned.data) return;
    opened.current = req;
    setFrom(owned.data.length ? 'own' : 'gallery');
  }, [req, own, owned.data]);
  useEffect(() => { setKind(null); }, [req]);  // each window that asks opens on the kind it asked for
  if (!req) return null;
  const close = () => { setPicked([]); req.done([]); };
  // what is answered to an extension with pictures of its own: each picture of the gallery taken as one of them
  const done = async (cards: Card[]) => {
    if (!own) return req.done(cards);
    setTaking(true);
    const out: Card[] = [];
    for (const c of cards) {
      try { out.push(c.owned ? c : { ...(await ok(client.POST('/api/owned/{owner}/of/{iid}', { params: { path: { owner: own.id, iid: c.id } } }))) as Card, owned: true }); }
      catch (e) { toastError(e); }
    }
    setTaking(false);
    void qc.invalidateQueries({ queryKey: ['owned', own.id] });
    setPicked([]);
    req.done(out);
  };
  const drop = async (c: Card) => {
    if (!own || !await ask({ title: 'Delete this picture?', message: `The picture is deleted from ${own.label} for good. Where a movie uses it, the movie will ask for another.`, action: 'Delete', danger: true })) return;
    try { await ok(client.DELETE('/api/owned/{owner}/{iid}', { params: { path: { owner: own.id, iid: c.id } } })); } catch (e) { toastError(e); }
    setPicked(p => p.filter(x => x.id !== c.id));
    void qc.invalidateQueries({ queryKey: ['owned', own.id] });
  };
  const toggle = (it: Card) => {
    if (!req.many) { setPicked([]); return void done([it]); }
    setPicked(p => (p.some(x => x.id === it.id) ? p.filter(x => x.id !== it.id) : req.most && p.length >= req.most ? p : [...p, it]));
  };
  // Files of the device: each is added to the gallery (as its Add files does), then chosen like any file there. One
  // that is not of the kind asked for, or is refused, is said; the others are taken.
  const fromDevice = async (files: File[]) => {
    if (!files.length) return;
    const wanted = (c: Card) => shown === kindOf(c.path).id || req.kind === 'all';
    const got: Card[] = [];
    setAdding(files.length);
    for (const f of req.many ? files : files.slice(0, 1)) {
      try {
        const c = own ? { ...(await keepOwn(own.id, f)), owned: true } : await ok(client.GET('/api/images/{iid}', { params: { path: { iid: await addOne(f) } } })) as Card;
        if (wanted(c)) got.push(c); else toastError(new Error(`${f.name} was added to ${own ? own.label : 'the gallery'}. It is not a ${shown === 'images' ? 'picture' : kinds.all().find(k => k.id === shown)?.one ?? 'file of that kind'}, so it was not chosen.`));
      } catch (e) { toastError(e); }
    }
    setAdding(0);
    // (shown among the extension's own, and that stands: a list of them that arrives late, read before this one was kept,
    // said there were none and showed the gallery instead, where the picture just added is not)
    if (own) { opened.current = req; void qc.invalidateQueries({ queryKey: ['owned', own.id] }); setFrom('own'); } else void list.refetch();
    if (!got.length || usePicking.getState().request !== req) return;  // (the window was closed meanwhile: only added)
    if (!req.many) { setPicked([]); return void done([got[0]]); }
    setPicked(p => { const all = [...p, ...got.filter(c => !p.some(x => x.id === c.id))]; return req.most ? all.slice(0, req.most) : all; });
  };
  const theirs = kinds.all().find(k => k.id === req.kind && k.id !== 'images' && k.id !== 'videos');  // a kind an extension added: its own endings
  const accept = theirs ? theirs.ext.join(',') : ACCEPT.split(',').filter(t => req.kind === 'all' || (req.kind === 'videos') === (t.startsWith('video/') || t === '.mkv' || t === '.mov')).join(',');
  const text = query.trim().toLowerCase();
  const items = mine ? (owned.data ?? []).map(c => ({ ...c, owned: true })).filter(c => !text || c.path.toLowerCase().includes(text) || c.v.startsWith(text)) : list.data?.items ?? [];
  const loading = mine ? owned.isFetching : list.isFetching;
  return <Dialog opened onClose={close} title={req.title} size={900} onTop>
    <Group justify="space-between" mb="sm">
      <Group gap="xs">
        {own && <Segmented<'own' | 'gallery'> aria-label="Pictures of" data={[['own', own.label], ['gallery', 'Gallery']]} value={from} onChange={setFrom} />}
        {req.kind === 'all' && !mine && <Segmented<Kind> data={[['videos', 'Videos'], ['images', 'Pictures']]} value={kind} onChange={setKind} />}
      </Group>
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
        return <span key={c.id} className={s.cell}>
          <Clickable className={s.item} data-picked={n >= 0 || undefined} aria-pressed={n >= 0} onClick={() => toggle(c)} title={mine ? undefined : c.path.split('/').pop()}>
            <img src={c.thumb} alt="" loading="lazy" />
            {n >= 0 && <span className={s.order}>{n + 1}</span>}
          </Clickable>
          {mine && !look && <span className={s.drop}><IconButton icon="trash" label="Delete this picture" size={24} iconSize={14} onClick={() => void drop(c)} /></span>}
        </span>;
      })}
    </div>
    {!items.length && <Hint>{loading ? 'Loading…' : mine ? `${own!.label} has no pictures of its own yet. Choose From your device, or take one from the gallery.` : 'Nothing here.'}</Hint>}
    {req.many && <Group justify="space-between" mt="sm">
      <Hint>{picked.length ? `${picked.length} chosen, placed in this order` : req.most ? `Choose up to ${req.most}` : 'Choose one or more'}</Hint>
      <Group gap="xs">
        <Button tone="quiet" onClick={close}>Cancel</Button>
        <Button tone="primary" disabled={!picked.length} loading={taking} onClick={() => void done(picked)}>Add</Button>
      </Group>
    </Group>}
  </Dialog>;
}
