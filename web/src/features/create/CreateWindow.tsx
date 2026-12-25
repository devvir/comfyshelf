// A new task from the top bar, in at most two steps before the usual New task. First, from what (words, or a file of
// yours: the file says whether it is an image or a video) and to what (an image or a video; a video stays a video).
// Then, for a file that several things can be done with, which one: the image menu's own list (gallery/actions,
// workOn). New task opens for that kind alone (workflow "kind:..."), and the model picked there decides the rest.
import { useRef, useState } from 'react';
import type { ImageDetail } from '../../api/types';
import { client, ok } from '../../api/client';
import { isVideo } from '../../lib/format';
import { useSession } from '../../store/session';
import { Button, Dialog, FormGrid, FormRow, Group, Hint, ProgressBar, Segmented, toastError, type MenuEntry } from '../../ui';
import { ACCEPT, addOne } from '../adding/adding';
import { applicable } from '../apply/applying';
import { newTask, workOn } from '../gallery/actions';
import s from './CreateWindow.module.css';

type From = 'text' | 'file';
type To = 'image' | 'video';
type Choice = { label: string; run: () => void };
const PLAIN = { shiftKey: false, ctrlKey: false, metaKey: false };

/** What a menu's entries offer, in groups: its own, then each submenu's under its name (Extend: LTX). */
const grouped = (group: string, list: MenuEntry[]) => [{ group, items: only(list) },
  ...list.flatMap(e => typeof e === 'object' && 'sub' in e ? [{ group: `${group}: ${e.label}`, items: only(e.sub) }] : [])];
const only = (list: MenuEntry[]): Choice[] => list.flatMap(e => typeof e === 'object' && 'run' in e && !e.disabled ? [{ label: e.label, run: () => e.run(PLAIN) }] : []);

/** What can be made of a file, by group: what the image menu offers for it that ends in that kind of file. */
function choicesFor(it: ImageDetail, to: To): { group: string; items: Choice[] }[] {
  const { extend, enhance } = workOn(it, [it]);
  const groups = isVideo(it.path) ? [...grouped('Extend', extend), { group: 'Enhance', items: only(enhance) }]
    : to === 'video' ? [{ group: 'New', items: [{ label: 'A video that starts from this image...', run: () => newTask(it, [it], 'kind:i2v') }] }]
    : [{ group: 'New', items: [{ label: 'Change the image with a prompt...', run: () => newTask(it, [it], 'kind:i2i') },
        ...(it.has_meta && it.prompt_hash ? [{ label: 'New task from its settings...', run: () => newTask(it) }] : [])] },
      { group: 'Enhance', items: only(enhance) }];
  return groups.filter(g => g.items.length);
}

function Steps({ close }: { close: () => void }) {
  const [from, setFrom] = useState<From>('text'), [to, setTo] = useState<To>('image');
  const [it, setIt] = useState<ImageDetail | null>(null), [adding, setAdding] = useState<string | null>(null);  // the file, once it is in the gallery; its name on its way
  const [pick, setPick] = useState<{ group: string; items: Choice[] }[] | null>(null);  // the second step
  const input = useRef<HTMLInputElement>(null), turn = useRef(0);
  const video = !!it && isVideo(it.path);

  const take = async (f: File | undefined) => {
    if (!f) return;
    const mine = ++turn.current;  // another file chosen meanwhile: this one is only added to the gallery
    setFrom('file'); setIt(null); setAdding(f.name);
    try {
      const id = await addOne(f);
      const [d] = await Promise.all([ok(client.GET('/api/images/{iid}', { params: { path: { iid: id } } })), applicable()]);
      if (mine !== turn.current) return;
      setIt(d);
      if (isVideo(d.path)) setTo('video');
    } catch (e) { if (mine === turn.current) toastError(e); }
    if (mine === turn.current) setAdding(null);
  };
  const go = (c: Choice) => { close(); c.run(); };
  const next = () => {
    if (from === 'text') { close(); useSession.getState().set({ gen: to === 'image' ? {} : { workflow: 'kind:t2v' } }); return; }
    const groups = choicesFor(it!, to), all = groups.flatMap(g => g.items);
    if (all.length === 1) go(all[0]); else setPick(groups);
  };

  if (pick) return <div className={s.body}>
    {!pick.length && <Hint>Nothing here works on this {video ? 'video' : 'image'} yet. The templates that do need the engine to be running.</Hint>}
    {pick.map(g => <section key={g.group}><h3 className={s.group}>{g.group}</h3>
      <div className={s.choices}>{g.items.map(c => <Button key={c.label} onClick={() => go(c)}>{c.label}</Button>)}</div></section>)}
    <Group justify="flex-end" mt="auto" pt="md"><Button onClick={() => setPick(null)}>Back</Button></Group>
  </div>;
  return <div className={s.body}
    onDragOver={e => { if ([...e.dataTransfer.types].includes('Files')) e.preventDefault(); }}
    onDrop={e => { if (e.dataTransfer.files.length) { e.preventDefault(); void take(e.dataTransfer.files[0]); } }}>
    <FormGrid>
      <FormRow label="From"><Segmented aria-label="From" value={from} onChange={v => setFrom(v as From)} data={[['text', 'Text'], ['file', 'Image or video']]} /></FormRow>
      <FormRow label="To"><Segmented aria-label="To" value={to} onChange={v => setTo(v as To)}
        data={[{ value: 'image', label: 'Image', disabled: from === 'file' && video }, { value: 'video', label: 'Video' }]} /></FormRow>
    </FormGrid>
    <div className={s.file} data-on={from === 'file' || undefined} inert={from !== 'file'}>
      {it ? <img src={it.thumb} alt={video ? 'Your video' : 'Your image'} /> : adding ? <div className={s.wait}><Hint>Adding {adding}…</Hint><ProgressBar w={160} value={100} animated /></div> : <Hint>The file is added to your gallery.</Hint>}
      <Button onClick={() => input.current?.click()} disabled={!!adding}>{it ? 'Upload another...' : 'Upload...'}</Button>
      <input ref={input} type="file" hidden accept={ACCEPT} aria-label="Image or video" onChange={e => { const f = e.target.files?.[0]; e.target.value = ''; void take(f); }} />
    </div>
    <Group justify="flex-end" mt="md"><Button onClick={close}>Cancel</Button>
      <Button tone="primary" disabled={from === 'file' && !it} onClick={next}>Continue</Button></Group>
  </div>;
}

export function CreateWindow() {
  const open = useSession(x => x.creating), set = useSession(x => x.set), close = () => set({ creating: false });
  return <Dialog opened={open} onClose={close} title="New task" size={520}>{open && <Steps close={close} />}</Dialog>;
}
