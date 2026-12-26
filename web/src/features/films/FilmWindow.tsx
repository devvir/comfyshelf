// Scenes: a film written scene by scene. The pictures of its characters and places, what holds for every scene, and each
// scene's prompt and length; under them the settings of the template that makes the scenes. Queueing makes the scenes that
// are new or changed, each a job of its own, and the film is joined once they are all there (app/films.py).
import { useEffect, useMemo, useState } from 'react';
import { client, errorText, ok } from '../../api/client';
import { queryClient } from '../../api/queries';
import type { ApplySetting, Film, FilmScene } from '../../api/types';
import { counted, dur } from '../../lib/format';
import { ask, Button, Dialog, DialogBody, DialogHeader, Dropdown, FormGrid, FormRow, GhostButton, Hint, IconButton, KeepOriginal, NumberField, PictureOrder, QueueFooter, SortHandle, Tag, TextArea, TextField, toast, Toggle, useDirty, useSortable } from '../../ui';
import { TemplateSettings, useTemplateForm } from '../apply/form';
import { pick } from '../picker/picking';
import { RewriteWindow } from '../prompting/RewriteWindow';
import { asked } from '../queue/asking';
import { whyBlocked } from '../task/blocked';
import { MemoryNote } from '../task/MemoryNote';
import { OpenedWindows, openedWindows, useDraft } from '../task/opened';
import { usePlanned } from '../task/planned';
import { applicable } from '../apply/applying';
import { reordered, sceneOf, type SceneDraft, type Script, scriptOf, split, toMake, whole } from './script';
import { again, FILMS, type FilmRequest, makesScenes, useFilm, useFilmWindow, wayOf } from './store';
import s from './Film.module.css';

const windows = openedWindows<FilmRequest>('film');
export const closeFilm = windows.closeShown;

export function FilmWindows() {
  const req = useFilmWindow(x => x.req);
  return <OpenedWindows of={windows} title="Scenes" req={req} clear={() => useFilmWindow.setState({ req: null })}>
    {(it, done) => <Dialog opened onClose={done} size={900}><Loaded req={it} close={done} /></Dialog>}
  </OpenedWindows>;
}

type Draft = { script: Script; edits: Record<string, unknown> };

/** The window once what it starts from is known: a film's script as the server has it, or a new one. */
function Loaded({ req, close }: { req: FilmRequest; close: () => void }) {
  const { data: film, error } = useFilm(req.film);
  if (req.film != null && !film) return <><DialogHeader title="Scenes" onClose={close} /><DialogBody>{error ? <Hint tone="error">{errorText(error)}</Hint> : <Hint>Loading…</Hint>}</DialogBody></>;
  return <Window req={req} film={film} close={close} />;
}

const STATE: Record<string, string> = { adding: 'Adding to the queue', waiting: 'Waiting', running: 'Being made', done: 'Done', failed: 'Failed', none: 'No video' };

function Window({ req, film, close }: { req: FilmRequest; film: Film | undefined; close: () => void }) {
  const [had, saveDraft] = useDraft<Draft>();
  const [script, setScript] = useState<Script>(() => had?.script ?? (film ? scriptOf(film) : { path: req.path!, title: '', pictures: req.pictures ?? [], common: '', music: false, keep: false, scenes: [sceneOf(), sceneOf()] }));
  const change = (x: Partial<Script>) => setScript(was => ({ ...was, ...x }));
  const { path, title, pictures, common, music, keep, scenes } = script, first = pictures.find(p => p.thumb)?.id;
  // the settings are the template's own whatever the picture: asked with the first there is
  const form = useTemplateForm(first != null ? [path, first, req.opened] : null, () => ok(client.GET('/api/apply/{iid}/settings', { params: { path: { iid: first! }, query: { path } } })), had?.edits ?? film?.settings);
  const { missing, blocked, data } = form, seconds = data?.settings.find(x => x.name === 'Seconds');
  const [ways, setWays] = useState(makesScenes), most = ways.find(t => t.path === path)?.together?.max ?? 9;
  useEffect(() => { void applicable().then(() => setWays(makesScenes())); }, []);
  const [busy, setBusy] = useState(false), [failed, setFailed] = useState<string | null>(null), [story, setStory] = useState(false);

  const settings = form.changed;
  const n = toMake(script, settings, film), rejoin = !!film && !n && reordered(script, film);
  const changed = film ? n > 0 && (JSON.stringify({ ...script, scenes: script.scenes.map(x => [x.id, x.prompt, x.seconds, !!x.again]) }) !== JSON.stringify({ ...scriptOf(film), scenes: film.scenes.map(x => [x.id, x.prompt, x.seconds, false]) }) || form.edited) || rejoin || title !== film.title || keep !== film.keep
    : !!(title || common || form.edited || scenes.some(x => x.prompt.trim()));
  useDirty(!busy && changed);
  useEffect(() => { saveDraft(changed ? { script, edits: form.edits } : undefined); }, [script, form.edits, changed, saveDraft]);

  const setScene = (key: string, x: Partial<SceneDraft>) => setScript(was => ({ ...was, scenes: was.scenes.map(y => y.key === key ? { ...y, ...x } : y) }));
  const order = useSortable(scenes.map(x => x.key), keys => setScript(was => ({ ...was, scenes: keys.map(k => was.scenes.find(x => x.key === k)!) })));
  const total = scenes.reduce((a, x) => a + (x.seconds || 0), 0);
  const addPictures = async () => {
    const more = (await pick({ title: 'Add pictures', kind: 'images', many: true, most: most - pictures.length })).filter(c => !pictures.some(p => p.id === c.id));
    if (more.length) setScript(was => ({ ...was, pictures: [...was.pictures, ...more.map(c => ({ id: c.id, thumb: c.thumb }))] }));
  };
  const use = async (text: string) => {
    const told = split(text);
    if (!told.length) return;
    if (scenes.some(x => x.prompt.trim()) && !await ask({ title: 'Replace the scenes?', message: 'The scenes written so far will be replaced by the story\'s.', action: 'Replace', danger: true })) return;
    change({ scenes: told.map(t => sceneOf(t, Number(seconds?.value ?? 5))) });
  };
  const send = async (front: boolean) => {
    if (busy) return;
    setBusy(true); setFailed(null);
    try {
      const r = await ok(client.POST('/api/films', { body: { id: film?.id ?? null, title, path, pictures: pictures.map(p => p.id), common, music, keep, settings, front,
        scenes: scenes.map(x => ({ id: x.id ?? null, prompt: x.prompt, seconds: x.seconds, seed: x.seed ?? null, again: !!x.again })) } }));
      queryClient.setQueryData([FILMS, r.film.id], r.film); again();
      if (r.queued.sent || r.queued.adding || r.queued.failed) asked(r.queued, 'scene', 'scene', front);
      else toast(r.film.joining ? 'The film is being joined.' : 'Film saved.');
      close();
    } catch (e) { setFailed(errorText(e)); }
    finally { setBusy(false); }
  };
  const empty = scenes.findIndex(x => !x.prompt.trim()), gone = pictures.some(p => !p.thumb);
  const why = failed ?? (gone ? 'A picture is no longer in the gallery. Remove it.' : !pictures.length ? 'Add a picture.' : whyBlocked({ missing: missing?.length }));
  const unready = scenes.length < 2 || empty >= 0;
  // what its longest scene asks of the machine, as the window stands
  const longest = Math.max(...scenes.map(x => x.seconds || 0)), asks = form.edits;
  const plannedFor = useMemo(() => data && first != null ? { path, image_ids: pictures.filter(p => p.thumb).slice(0, 2).map(p => p.id), values: { ...asks, Seconds: longest }, artifact: null, retry: false } : null,
    [data, first, path, pictures, asks, longest]);
  const { plan } = usePlanned(plannedFor && plannedFor.image_ids.length > 1 ? plannedFor : null, blocked, (body, signal) => ok(client.POST('/api/apply/plan', { body, signal })));

  return <>
    <DialogHeader title="Scenes" subtitle={film?.title || undefined} onClose={close} />
    <DialogBody>
      <FormGrid>
        <FormRow label="Title" tip="The film's name. Its file and its scenes in the queue are named by it."><TextField value={title} onChange={v => change({ title: v })} placeholder="Untitled" aria-label="Title" /></FormRow>
        <FormRow label="Pictures" tip="The characters, objects and places of the film. The scenes call each by its number, such as the man in picture 1. A scene is made from the pictures it names, or from all of them when it names none.">
          <div className={s.pictures}>
            <PictureOrder pictures={pictures} name={i => `Picture ${i + 1}`} onOrder={ids => change({ pictures: ids.map(id => pictures.find(p => p.id === id)!) })}
              onRemove={id => change({ pictures: pictures.filter(p => p.id !== id) })} />
            <Button size="compact-sm" disabled={pictures.length >= most} title={pictures.length >= most ? `Up to ${most} pictures` : undefined} onClick={() => void addPictures()}>Add pictures...</Button>
          </div></FormRow>
        <FormRow label="Every scene" tip="Said of every scene, before its own prompt: the place, the light, the style, what a character wears.">
          <TextArea minRows={2} maxRows={6} value={common} onChange={v => change({ common: v })} placeholder="A small cafe at dusk, warm light, 35mm film." aria-label="Every scene" /></FormRow>
      </FormGrid>
      <div className={s.head}><b>{scenes.length} {counted(scenes.length, 'scene')}</b><span className="muted">{dur(total)}</span><span className={s.space} />
        <GhostButton size="compact-sm" onClick={() => setStory(true)}>Split a story...</GhostButton></div>
      <ol className={s.scenes}>
        {order.ids.map((key, i) => { const x = scenes.find(y => y.key === key); return x && <Scene key={key} at={i + 1} x={x} was={film?.scenes.find(y => y.id === x.id)} all={!!film && whole(script, settings, film)} seconds={seconds} rows={order.row(key)}
          handle={<SortHandle {...order.handle(key, `Move scene ${i + 1}`)} />} onChange={v => setScene(key, v)} onRemove={scenes.length > 1 ? () => change({ scenes: scenes.filter(y => y.key !== key) }) : undefined} />; })}
      </ol>
      <Button size="compact-sm" onClick={() => change({ scenes: [...scenes, sceneOf('', scenes.at(-1)?.seconds ?? 5)] })}>Add scene</Button>
      <div className={s.settings}><FormGrid>
        {ways.length > 1 && <FormRow label="Made with" tip="The template that makes the scenes. A film can be written and tried with a fast one, then made again with another.">
          <Dropdown data={ways.map(t => ({ value: t.path, label: wayOf(t) }))} value={path} onChange={v => change({ path: v })} aria-label="Made with" /></FormRow>}
        <TemplateSettings form={form} without={['Prompt', 'Seconds']} />
        <FormRow label="Music" tip="Lets each scene have background music of its own. The music of one scene does not go on in the next, so without it one track can be laid over the whole film in the video editor.">
          <Toggle checked={music} onChange={v => change({ music: v })} label="Each scene has its own" /></FormRow>
        {film && <KeepOriginal value={keep} onChange={v => change({ keep: v })} label="Keep the current film" tip="The film as it is stays in the gallery beside the new one. Off: it goes to the trash once the new film is joined." />}
      </FormGrid></div>
    </DialogBody>
    <QueueFooter label={n ? `Queue ${n}` : rejoin ? 'Join again' : 'Save'} disabled={!data || unready || (!!film && !n && !changed)} why={why} busy={busy} onQueue={f => void send(f)} onClose={close}
      status={film?.error ? <span className="bad">{film.error}</span> : film?.joining ? <small>The film is being joined</small>
        : scenes.length < 2 ? <small>A film has two scenes or more</small> : empty >= 0 ? <small>Scene {empty + 1} is empty</small>
        : plan?.memory ? <MemoryNote note={plan.memory} can={(f, u) => !!form.holds(f)?.options?.includes(u)} onUse={form.lighter} />
        : film && n < scenes.length && n > 0 ? <small>The other scenes keep their videos</small> : <small>Joined once every scene is made</small>} />
    {story && <RewriteWindow opened text="" family={null} parts={Math.max(4, scenes.length)} film={{ pictures: pictures.length }} onUse={t => void use(t)} onClose={() => setStory(false)} />}
  </>;
}

/** A scene: its place, how it is doing, its length and its prompt. */
function Scene({ at, x, was, all, seconds, rows, handle, onChange, onRemove }: { at: number; x: SceneDraft; was?: FilmScene; all: boolean /* every scene is made again */; seconds?: ApplySetting; rows: Record<string, unknown>; handle: React.ReactNode;
  onChange: (v: Partial<SceneDraft>) => void; onRemove?: () => void }) {
  const edited = !was || all || x.again || x.prompt.trim() !== was.prompt || x.seconds !== was.seconds, name = `Scene ${at}`;
  return <li data-scene={at} {...rows} className={`${s.scene} ${rows.className ?? ''}`}>
    <div className={s.bar}>{handle}<b>{name}</b>
      {was && <span data-state><Tag tone={edited || was.state === 'failed' || was.state === 'none' ? 'warn' : was.state === 'done' ? 'accent' : 'info'} title={was.error ?? undefined}>{edited ? 'To be made again' : STATE[was.state] ?? was.state}</Tag></span>}
      <span className={s.space} />
      <NumberField kind="float" size="xs" w={86} min={1} max={seconds?.max && seconds.max < 60 ? seconds.max : 60} step={0.5} decimalScale={1} value={x.seconds} suffix=" s" onChange={v => onChange({ seconds: Number(v) || 0 })} aria-label={`Length of scene ${at}`} title={seconds?.tip} />
      {was && <IconButton icon="scan" label={x.again ? 'Keep its video' : 'Make again'} tip={x.again ? 'Keep its video' : 'Make again with another seed'} aria-pressed={!!x.again} size={28} iconSize={16} onClick={() => onChange({ again: !x.again })} />}
      <IconButton icon="trash" label={`Remove scene ${at}`} size={28} iconSize={16} disabled={!onRemove} onClick={() => onRemove?.()} />
    </div>
    <div className={s.told}>
      {was?.video && <a className={s.video} href={was.video.file} target="_blank" rel="noopener" title="Open the scene's video"><img src={was.video.thumb} alt={`${name}'s video`} /></a>}
      <TextArea className={s.words} minRows={3} maxRows={12} value={x.prompt} onChange={v => onChange({ prompt: v })} aria-label={name}
        placeholder={at === 1 ? 'Wide shot of the cafe. The man in picture 1 opens the door and looks around. Audio: cups, low voices.' : 'Close-up of the woman in picture 2. She looks up and says: "You came."'} />
    </div>
    {was?.state === 'failed' && was.error && !edited && <Hint tone="error">{was.error}</Hint>}
  </li>;
}
