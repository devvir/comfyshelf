// One movie: who is in it and the story on one side, its scenes on the other. What is written is saved as it is typed.
// Queue makes the scenes that are new or changed, each a job of its own, and they are joined once all are there.
import { useEffect, useState } from 'react';
import { asked, Button, Dialog, DialogBody, Dropdown, errorText, FormGrid, FormRow, Group, Hint, KeepOriginal, panel, QueueButton, TabView, TemplateMemory, TemplateSettings, TextField, Toggle, toast, useTemplate, type Queued } from 'comfyshelf';
import { Cast } from './Cast';
import { nameOf, useMovie, useWays, wayOf, type Writing } from './movies';
import { Scenes } from './Scenes';
import { Story } from './Story';
import type { Movie } from './types';
import s from './Movie.module.css';

export function MovieView({ id, rename, home }: { id: number; rename: (title: string) => void; home: () => void }) {
  const w = useMovie(id), title = w.draft?.title;
  useEffect(() => { if (title !== undefined) rename(nameOf({ title })); }, [title, rename]);
  if (!w.draft || !w.movie) return <TabView tools={<Button size="compact-sm" onClick={home}>All movies</Button>}>{w.error ? <Hint tone="error">{errorText(w.error)}</Hint> : <Hint>Loading…</Hint>}</TabView>;
  return <Written w={w} movie={w.movie} home={home} />;
}

function Written({ w, movie, home }: { w: Writing; movie: Movie; home: () => void }) {
  const draft = w.draft!, ways = useWays(), [settings, setSettings] = useState(false), [busy, setBusy] = useState(false);
  const pictures = draft.cast.flatMap(m => m.picture != null && m.thumb ? [m.picture] : []);
  const form = useTemplate(draft.path, pictures[0] ?? null, movie.settings), changed = JSON.stringify(form.changed);
  const { change } = w;
  useEffect(() => { if (changed !== JSON.stringify(draft.settings) && form.data) change({ settings: JSON.parse(changed) as Record<string, unknown> }); }, [changed]);  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (ways.length && !ways.some(t => t.path === draft.path)) change({ path: ways[0].path }); }, [ways, draft.path, change]);
  const n = movie.to_make, missing = form.missing?.length;
  const make = async (front: boolean, again: number[] = []) => {
    setBusy(true);
    const r = await w.ask<{ movie: Movie; queued: Queued }>('POST', 'make', { front, again }, x => x.movie);
    setBusy(false);
    if (!r) return;
    if (r.queued.sent || r.queued.adding || r.queued.failed) { try { asked(r.queued, 'scene', 'scene', front); } catch (e) { toast(errorText(e)); } }
    else if (r.movie.joining) toast('The scenes are being joined.');
  };
  const wrong = movie.scenes.find(x => x.problem && (x.stale || x.state === 'none' || x.state === 'failed'))?.problem;
  const says = w.failed ? <span className="bad">Not saved. {w.failed}</span> : movie.error ? <span className="bad">{movie.error}</span>
    : missing ? <span className="warn">Model files are missing</span> : movie.joining ? 'The scenes are being joined'
    : wrong ? wrong : !movie.scenes.length ? '' : movie.scenes.length < 2 ? 'Joined from two scenes on' : n ? '' : movie.scenes.some(x => x.state !== 'done') ? 'Being made' : 'Made';
  const longest = Math.max(5, ...movie.scenes.map(x => x.seconds));
  return <TabView keep={`movie-${movie.id}`} tools={<>
    <Button size="compact-sm" onClick={home}>All movies</Button>
    <TextField className={s.title} size="xs" value={draft.title} onChange={v => change({ title: v })} placeholder="Untitled movie" aria-label="Title" />
    <span className={s.status} data-status>{says}</span>
    <span className={s.space} />
    {movie.video && <Button size="compact-sm" onClick={() => panel.open(movie.video!.id)}>Show the movie</Button>}
    <Button size="compact-sm" onClick={() => setSettings(true)}>Settings...</Button>
    <QueueButton label={n ? `Queue ${n}` : 'Queue'} busy={busy} disabled={!n || !!missing || !!movie.writing} onQueue={f => void make(f)} />
  </>}>
    <div className={s.fits}><div className={s.page}>
      <div className={s.side}><Cast w={w} there={new Set(movie.scenes.flatMap(x => x.who))} /><Story w={w} /></div>
      <Scenes w={w} onAgain={x => void make(false, [x])} />
    </div></div>
    <Dialog opened={settings} onClose={() => setSettings(false)} title="Movie settings" size={620}>
      <DialogBody><FormGrid>
        <FormRow label="Made with" tip="The template that makes the scenes. A movie can be tried with a fast one, then made again with another.">
          <Dropdown data={ways.map(t => ({ value: t.path, label: wayOf(t) }))} value={draft.path} onChange={v => v && change({ path: v })} aria-label="Made with" /></FormRow>
        {pictures.length ? <TemplateSettings form={form} without={['Prompt', 'Seconds']} /> : <FormRow full><Hint>The template's settings are shown once somebody in the cast has a picture.</Hint></FormRow>}
        <FormRow label="Shots in" tip="The language the shots are written in when a language model writes the scenes. Video models follow English best. What somebody says stays in its own language.">
          <Dropdown data={[{ value: 'en', label: 'English' }, { value: 'story', label: 'The language of the story' }]} value={draft.language} onChange={v => v && change({ language: v })} aria-label="Shots in" /></FormRow>
        <FormRow label="Music" tip="Lets each scene have background music of its own. The music of one scene does not go on in the next, so without it one track can be laid over the whole movie in the video editor.">
          <Toggle checked={draft.music} onChange={v => change({ music: v })} label="Each scene has its own" /></FormRow>
        <KeepOriginal value={draft.keep} onChange={v => change({ keep: v })} label="Keep earlier versions" tip="When scenes change and the movie is joined again, the one before stays in the gallery. Off: it goes to the trash." />
      </FormGrid>
        <Group justify="space-between" mt="md"><TemplateMemory form={form} path={draft.path} pictures={pictures.slice(0, 2)} values={{ Seconds: longest }} /><span className={s.space} /><Button tone="primary" onClick={() => setSettings(false)}>Done</Button></Group></DialogBody>
    </Dialog>
  </TabView>;
}
