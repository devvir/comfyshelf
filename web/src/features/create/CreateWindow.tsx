// A new task from the top bar, in at most two steps before the usual New task. First, from what (words, or a file of
// yours: the file says whether it is an image or a video) and to what (an image, a video, or a kind an extension adds:
// a 3D model; a video stays a video). Then, for a file that several things can be done with, which one: the image
// menu's own list (gallery/actions, workOn). New task opens for that kind alone (workflow "kind:..."), and the model
// picked there decides the rest. Between the two, a file may have steps of its own (app/taskSteps.ts: a video trimmed
// to the part to work on), each one skipped with a button.
//
// An image brought here is for this task: it is kept apart from the gallery (adding/own.ts), and what is made keeps
// it as what it started from. It goes to the gallery when the person says so, or chooses to work on the image
// itself (an enhancement's result takes its place there).
import { useRef, useState } from 'react';
import type { Card, ImageDetail } from '../../api/types';
import { client, ok } from '../../api/client';
import { isVideo } from '../../lib/format';
import { taskSteps } from '../../app/taskSteps';
import { extensionsRun } from '../../extension/run';
import { kinds, type PageKind } from '../../lib/kinds';
import { useSession } from '../../store/session';
import { Button, Dialog, FormGrid, FormRow, Group, Hint, ProgressBar, Segmented, toastError, Check, type MenuEntry } from '../../ui';
import { ACCEPT, addOne } from '../adding/adding';
import { dropOwn, keepOwn, TASKS } from '../adding/own';
import { applicable } from '../apply/applying';
import { newTask, workOn } from '../gallery/actions';
import { pick as pickFile } from '../picker/picking';
import s from './CreateWindow.module.css';

type From = 'text' | 'file';
type To = string;  // 'image', 'video', or the id of a kind an extension adds
type Choice = { label: string; run: () => void | Promise<void> };
type Source = Card | ImageDetail;
const PICTURE = /\.(png|jpe?g|webp|bmp|tiff?|gif)$/i;
const cap = (t: string) => t.charAt(0).toUpperCase() + t.slice(1);
const PLAIN = { shiftKey: false, ctrlKey: false, metaKey: false };

/** What a menu's entries offer, in groups: its own, then each submenu's under its name (Extend: LTX). */
const grouped = (group: string, list: MenuEntry[]) => [{ group, items: only(list) },
  ...list.flatMap(e => typeof e === 'object' && 'sub' in e ? [{ group: `${group}: ${e.label}`, items: only(e.sub) }] : [])];
const only = (list: MenuEntry[]): Choice[] => list.flatMap(e => typeof e === 'object' && 'run' in e && !e.disabled ? [{ label: e.label, run: () => e.run(PLAIN) }] : []);

/** What can be made of a file, by group: what the image menu offers for it that ends in that kind of file. made: the
 *  kind an extension adds, when that is what is asked for. */
function choicesFor(it: Source, to: To, made?: PageKind): { group: string; items: Choice[] }[] {
  const video = isVideo(it.path), kind = made?.from?.[video ? 'video' : 'image'];
  if (made) return kind ? [{ group: 'New', items: [{ label: `${cap(made.one)} of this ${video ? 'video' : 'image'}...`, run: () => newTask(it, [it], kind) }] }] : [];
  const { extend, enhance } = workOn(it, [it]);
  const groups = video ? [...grouped('Extend', extend), { group: 'Enhance', items: only(enhance) }]
    : to === 'video' ? [{ group: 'New', items: [{ label: 'A video that starts from this image...', run: () => newTask(it, [it], 'kind:i2v') }] }]
    : [{ group: 'New', items: [{ label: 'Change the image with a prompt...', run: () => newTask(it, [it], 'kind:i2i') },
        ...('has_meta' in it && it.has_meta && it.prompt_hash ? [{ label: 'New task from its settings...', run: () => newTask(it) }] : [])] },
      { group: 'Enhance', items: only(enhance) }];
  return groups.filter(g => g.items.length);
}

function Steps({ close }: { close: () => void }) {
  const [from, setFrom] = useState<From>('text'), [to, setTo] = useState<To>('image');
  const [it, setIt] = useState<Source | null>(null), [adding, setAdding] = useState<string | null>(null);  // the file, once the server has it; what is said while it is on its way
  const [keep, setKeep] = useState(false), file = useRef<File | null>(null), own = useRef<number | null>(null);  // keep: the image goes to the gallery. own: it was kept apart, under this id
  const more = kinds.use().filter(k => k.from), made = more.find(k => k.id === to);
  const [pick, setPick] = useState<{ group: string; items: Choice[] }[] | null>(null);  // the second step
  const [step, setStep] = useState<number | null>(null);  // the file's own step being done (among those it has), before the second
  const steps = taskSteps.use().filter(x => it && 'file' in it && x.when(it as ImageDetail));
  const input = useRef<HTMLInputElement>(null), turn = useRef(0);
  const video = !!it && isVideo(it.path);

  const inGallery = async (f: File) => {
    const id = await addOne(f);
    const [d] = await Promise.all([ok(client.GET('/api/images/{iid}', { params: { path: { iid: id } } })), applicable()]);
    return d;
  };
  const take = async (f: File | undefined, toGallery = keep) => {
    if (!f) return;
    const mine = ++turn.current;  // another file chosen meanwhile: this one is only kept
    if (own.current != null) { void dropOwn(TASKS, own.current); own.current = null; }  // the one before, kept apart for a task that was not begun
    file.current = f;
    setFrom('file'); setIt(null); setAdding(`Adding ${f.name}…`);
    try {
      const apart = !toGallery && PICTURE.test(f.name);  // (a video is worked on where it is: it goes to the gallery)
      const d = apart ? (await Promise.all([keepOwn(TASKS, f), applicable()]))[0] : await inGallery(f);
      if (mine !== turn.current) return;
      own.current = apart ? d.id : null;
      setIt(d);
      if (isVideo(d.path)) setTo(t => more.find(k => k.id === t)?.from?.video ? t : 'video');
    } catch (e) { if (mine === turn.current) toastError(e); }
    if (mine === turn.current) setAdding(null);
  };
  /** One of the gallery's own, chosen in the window that lists them: it stays where it is. */
  const fromGallery = async () => {
    const [c] = await pickFile({ title: 'Choose an image or a video', kind: 'all', first: 'images', many: false });
    if (!c) return;
    const mine = ++turn.current;
    if (own.current != null) { void dropOwn(TASKS, own.current); own.current = null; }
    file.current = null;
    setFrom('file'); setIt(null); setAdding('Reading…');
    try {
      const [d] = await Promise.all([ok(client.GET('/api/images/{iid}', { params: { path: { iid: c.id } } })), applicable()]);
      if (mine !== turn.current) return;
      setIt(d);
      if (isVideo(d.path)) setTo(t => more.find(k => k.id === t)?.from?.video ? t : 'video');
    } catch (e) { if (mine === turn.current) toastError(e); }
    if (mine === turn.current) setAdding(null);
  };
  /** A choice that works on the image itself (an enhancement): the image goes to the gallery first, where its
   *  result takes its place. */
  const onItself = (label: string): Choice => ({ label, run: async () => {
    try {
      const d = await inGallery(file.current!);
      if (own.current != null) { void dropOwn(TASKS, own.current); own.current = null; }
      await choicesFor(d, to).flatMap(g => g.items).find(c => c.label === label)?.run();
    } catch (e) { toastError(e); }
  } });
  const choices = (x: Source) => choicesFor(x, to, made).map(g => own.current != null && g.group !== 'New' ? { ...g, items: g.items.map(c => onItself(c.label)) } : g);
  const go = (c: Choice) => { own.current = null; close(); void c.run(); };  // (the task has the image now: it is not dropped)
  const next = () => {
    if (from === 'text') { close(); useSession.getState().set({ gen: made?.from?.text ? { workflow: made.from.text } : to === 'image' ? {} : { workflow: 'kind:t2v' } }); return; }
    // (an extension's step is there once its code has run: a moment after the page opens)
    void extensionsRun().then(() => { if (taskSteps.all().some(x => x.when(it as ImageDetail))) setStep(0); else chosen(it!); });
  };
  const chosen = (x: Source) => {
    const groups = choices(x), all = groups.flatMap(g => g.items);
    if (all.length === 1) go(all[0]); else setPick(groups);
  };
  /** A step done (id: the file it made, which the task goes on with) or skipped: the next one, or what to make. */
  const after = async (id?: number) => {
    let now = it!;
    if (id != null && id !== now.id) {
      try { now = await ok(client.GET('/api/images/{iid}', { params: { path: { iid: id } } })); } catch (e) { return toastError(e); }
      setIt(now);
    }
    const rest = taskSteps.all().filter(x => x.when(now as ImageDetail)), at = step! + 1;
    if (id == null && at < steps.length) return setStep(at);
    if (id != null && rest.length > at) return setStep(at);
    setStep(null); chosen(now);
  };

  const can = (k: PageKind) => from === 'text' ? !!k.from?.text : it ? !!k.from?.[video ? 'video' : 'image'] : !!(k.from?.image || k.from?.video);
  // a video, or a file chosen from the gallery, is in the gallery: the box says so, and is not a choice
  const inGalleryNow = !!it && (video || (own.current == null && !keep));
  const doing = step != null && !pick ? steps[step] : null;
  if (doing && it) return <div className={s.body}>
    <h3 className={s.group}>{doing.title}</h3>
    <doing.View key={`${doing.id} ${it.id}`} it={it as ImageDetail} next={id => void after(id)}
      foot={primary => <Group justify="flex-end" mt="auto" pt="md" gap="sm">
        <Button onClick={() => setStep(step! > 0 ? step! - 1 : null)}>Back</Button>
        <Button onClick={() => void after()}>Skip</Button>
        {primary}
      </Group>} />
  </div>;
  if (pick) return <div className={s.body}>
    {!pick.length && <Hint>Nothing here works on this {video ? 'video' : 'image'} yet. The templates that do need the engine to be running.</Hint>}
    {pick.map(g => <section key={g.group}><h3 className={s.group}>{g.group}</h3>
      <div className={s.choices}>{g.items.map(c => <Button key={c.label} onClick={() => go(c)}>{c.label}</Button>)}</div></section>)}
    <Group justify="flex-end" mt="auto" pt="md"><Button onClick={() => { setPick(null); setStep(steps.length ? steps.length - 1 : null); }}>Back</Button></Group>
  </div>;
  return <div className={s.body}
    onDragOver={e => { if ([...e.dataTransfer.types].includes('Files')) e.preventDefault(); }}
    onDrop={e => { if (e.dataTransfer.files.length) { e.preventDefault(); void take(e.dataTransfer.files[0]); } }}>
    <FormGrid>
      <FormRow label="From"><Segmented aria-label="From" value={from} onChange={v => { setFrom(v as From); if (v === 'text' && made && !made.from?.text) setTo('image'); }} data={[['text', 'Text'], ['file', 'Image or video']]} /></FormRow>
      <FormRow label="To"><Segmented aria-label="To" value={to} onChange={v => setTo(v as To)}
        data={[{ value: 'image', label: 'Image', disabled: from === 'file' && video }, { value: 'video', label: 'Video' },
          ...more.map(k => ({ value: k.id, label: cap(k.one), disabled: !can(k) }))]} /></FormRow>
    </FormGrid>
    <div className={s.file} data-on={from === 'file' || undefined} inert={from !== 'file'}>
      {it ? <img src={it.thumb} alt={video ? 'Your video' : 'Your image'} /> : adding ? <div className={s.wait}><Hint>{adding}</Hint><ProgressBar w={160} value={100} animated /></div> : <Hint>{keep ? 'A file you upload is added to your gallery.' : 'An image you upload is used for this task only, and kept with what is made from it. A video you upload is added to your gallery: what is made from it takes its place there.'}</Hint>}
      <Group gap="xs"><Button onClick={() => void fromGallery()} disabled={!!adding}>Choose from the gallery...</Button>
        <Button onClick={() => input.current?.click()} disabled={!!adding}>{it ? 'Upload another...' : 'Upload...'}</Button></Group>
      <input ref={input} type="file" hidden accept={ACCEPT} aria-label="Image or video" onChange={e => { const f = e.target.files?.[0]; e.target.value = ''; void take(f); }} />
      <Check label={inGalleryNow ? 'This file is in the gallery' : 'Also keep an uploaded image in the gallery'} checked={keep || inGalleryNow} disabled={!!adding || inGalleryNow}
        onChange={v => { setKeep(v); if (file.current && it && !video) void take(file.current, v); }} />
    </div>
    <Group justify="flex-end" mt="md"><Button onClick={close}>Cancel</Button>
      <Button tone="primary" disabled={from === 'file' && !it} onClick={next}>Continue</Button></Group>
  </div>;
}

export function CreateWindow() {
  const open = useSession(x => x.creating), set = useSession(x => x.set), close = () => set({ creating: false });
  return <Dialog opened={open} onClose={close} title="New task" size={520}>{open && <Steps close={close} />}</Dialog>;
}
