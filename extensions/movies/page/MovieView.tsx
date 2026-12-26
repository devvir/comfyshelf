// One movie: who is in it, the story, and its scenes, each scrolling by itself. The story has the page until there are
// scenes, then they share it, as the divider between them says. What is written is saved as it is typed.
// Queue makes the scenes that are new or changed, each a job of its own, and they are joined once all are there.
import { useEffect, useRef, useState } from 'react';
import { asked, Button, Dialog, DialogBody, Dropdown, errorText, FormGrid, FormRow, Group, Hint, KeepOriginal, Needs, NumberField, panel, QueueButton, Resizer, TabView, TemplateMemory, TemplateSettings, TextArea, TextField, Toggle, toast, useNeeds, useTemplate, type Need, type Queued } from 'comfyshelf';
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

const STORY = 34, KEPT = 'comfyshelf.movies.story';  // the story's share of the page beside its scenes, in %, as left on this device
function useStoryShare() {
  const [share, set] = useState(() => { try { return Number(localStorage.getItem(KEPT)) || STORY; } catch { return STORY; } });
  return [share, (v: number) => { set(v); try { localStorage.setItem(KEPT, String(v)); } catch { /* not kept */ } }] as const;
}

function Written({ w, movie, home }: { w: Writing; movie: Movie; home: () => void }) {
  const draft = w.draft!, ways = useWays(), [settings, setSettings] = useState(false), [busy, setBusy] = useState(false);
  const pictures = draft.cast.flatMap(m => m.picture != null && m.thumb ? [m.picture] : []);
  const form = useTemplate(draft.path, pictures[0] ?? null, movie.settings), changed = JSON.stringify(form.changed);
  const { change } = w, page = useRef<HTMLDivElement>(null), [share, setShare] = useStoryShare(), split = draft.scenes.length > 0;
  useEffect(() => { if (changed !== JSON.stringify(draft.settings) && form.data) change({ settings: JSON.parse(changed) as Record<string, unknown> }); }, [changed]);  // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (ways.length && !ways.some(t => t.path === draft.path)) change({ path: ways[0].path }); }, [ways, draft.path, change]);
  const n = movie.to_make, needs: Need = { template: draft.path, values: form.changed }, missing = useNeeds(draft.path ? needs : null).ready === false;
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
    : movie.joining ? 'The scenes are being joined'
    : wrong ? wrong : !movie.scenes.length ? '' : movie.scenes.length < 2 ? 'Joined from two scenes on' : n ? '' : movie.scenes.some(x => x.state !== 'done') ? 'Being made' : 'Made';
  const longest = Math.max(5, ...movie.scenes.map(x => x.seconds));
  return <TabView flush tools={<>
    <Button size="compact-sm" onClick={home}>All movies</Button>
    <TextField className={s.title} size="xs" value={draft.title} onChange={v => change({ title: v })} placeholder="Untitled movie" aria-label="Title" />
    <span className={s.status} data-status>{says}</span>
    {draft.path && <Needs of={needs} />}
    <span className={s.space} />
    {movie.video && <Button size="compact-sm" onClick={() => panel.open(movie.video!.id)}>Show the movie</Button>}
    <Button size="compact-sm" onClick={() => setSettings(true)}>Settings...</Button>
    <QueueButton label={n ? `Queue ${n}` : 'Queue'} busy={busy} disabled={!n || missing || !!movie.writing} onQueue={f => void make(f)} />
  </>}>
    <div className={s.fits}><div ref={page} className={s.page} data-alone={!split || undefined} style={{ '--story': `${share}%` } as React.CSSProperties}>
      <div className={s.side}><Cast w={w} there={new Set(movie.scenes.flatMap(x => x.who))} />
        <label className={s.look}><span>In every scene</span>
          <TextArea minRows={2} maxRows={8} value={draft.look} onChange={v => change({ look: v })} placeholder="35mm film, warm light, muted colours." aria-label="In every scene" /></label></div>
      <Story w={w} />
      {split && <Resizer className={s.divider} label="Resize the story" sign={1} reset={innerWidth * STORY / 100} get={() => page.current?.querySelector<HTMLElement>('[data-story]')?.offsetWidth ?? 0}
        set={px => { const whole = page.current?.offsetWidth; if (whole) setShare(Math.max(15, Math.min(65, px / whole * 100))); }} />}
      {split && <Scenes w={w} onAgain={x => void make(false, [x])} />}
    </div></div>
    <Dialog opened={settings} onClose={() => setSettings(false)} title="Movie settings" size={620}>
      <DialogBody><FormGrid>
        <FormRow label="Made with" tip="The template that makes the scenes. A movie can be tried with a fast one, then made again with another.">
          <Dropdown data={ways.map(t => ({ value: t.path, label: wayOf(t) }))} value={draft.path} onChange={v => v && change({ path: v })} aria-label="Made with" /></FormRow>
        {pictures.length ? <TemplateSettings form={form} without={['Prompt', 'Seconds']} /> : <FormRow full><Hint>The template's settings are shown once somebody in the cast has a picture.</Hint></FormRow>}
        <FormRow label="Longest scene" tip="How long a scene may be. A longer scene keeps its people, place and voices together for longer, but takes more memory, and the model was made for up to 15 seconds.">
          <NumberField kind="int" min={5} max={60} suffix=" s" value={draft.longest} onChange={v => typeof v === 'number' && v >= 5 && change({ longest: Math.min(60, v) })} aria-label="Longest scene" /></FormRow>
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
