// One movie: who is in it, the story, and its scenes, each scrolling by itself. The story has the page until there are
// scenes, then they share it, as the divider between them says. What is written is saved as it is typed.
// Queue makes the scenes that are new or changed, each a job of its own, and they are joined once all are there.
import { useEffect, useRef, useState } from 'react';
import { asked, Button, errorText, Hint, Needs, panel, QueueButton, Resizer, TabView, TextField, toast, useNeeds, type Need, type Queued } from 'comfyshelf';
import { Brief } from './Brief';
import { ALL } from './kinds';
import { Members } from './Members';
import { makerOf, nameOf, readyWay, useChoices, useMovie, type Writing } from './movies';
import { People } from './People';
import { Scenes } from './Scenes';
import { Settings } from './Settings';
import { Story } from './Story';
import type { Movie } from './types';
import { Bar } from './Bar';
import s from './Movie.module.css';

export function MovieView({ id, rename, home, open }: { id: number; rename: (title: string) => void; home: () => void; open: (id: number, title: string) => void }) {
  const w = useMovie(id), title = w.draft?.title;
  useEffect(() => { if (title !== undefined) rename(nameOf({ title })); }, [title, rename]);
  if (!w.draft || !w.movie) return <TabView tools={<Bar home={home} open={open} />}>{w.error ? <Hint tone="error">{errorText(w.error)}</Hint> : <Hint>Loading…</Hint>}</TabView>;
  return <Written w={w} movie={w.movie} home={home} open={open} />;
}

const STORY = 34, KEPT = 'comfyshelf.movies.story';  // the story's share of the page beside its scenes, in %, as left on this device
function useStoryShare() {
  const [share, set] = useState(() => { try { return Number(localStorage.getItem(KEPT)) || STORY; } catch { return STORY; } });
  return [share, (v: number) => { set(v); try { localStorage.setItem(KEPT, String(v)); } catch { /* not kept */ } }] as const;
}

function Written({ w, movie, home, open }: { w: Writing; movie: Movie; home: () => void; open: (id: number, title: string) => void }) {
  const draft = w.draft!, all = useChoices(), [settings, setSettings] = useState(false), [busy, setBusy] = useState(false);
  const { change } = w, page = useRef<HTMLDivElement>(null), [share, setShare] = useStoryShare(), split = draft.scenes.length > 0;
  useEffect(() => { if (all && !makerOf(all, draft.path)) void readyWay(all.makers[0]).then(x => change({ path: x.path })); }, [all, draft.path, change]);  // (none, or one that is gone)
  const n = movie.to_make, needs: Need[] = [...movie.uses.map((template): Need => ({ template, values: movie.settings })), ...(movie.cuts ? ['movies:cutting'] : [])], missing = useNeeds(needs.length ? needs : null).ready === false;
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
  const there = new Set(movie.scenes.flatMap(x => x.who));
  return <TabView flush tools={<Bar home={home} open={open} />} strip={<div className={s.own}>
    <TextField className={s.title} size="xs" value={draft.title} onChange={v => change({ title: v })} placeholder="Untitled movie" aria-label="Title" />
    <span className={s.status} data-status>{says}</span>
    {needs.length > 0 && <Needs of={needs} />}
    <span className={s.space} />
    {!movie.video && !movie.joining && movie.scenes.length > 1 && movie.scenes.every(x => x.state === 'done' && !x.stale) && <Button size="compact-sm" title="The joined video is no longer in the gallery" onClick={() => void w.ask('POST', 'join', {})}>Join the scenes</Button>}
    {movie.video && <Button size="compact-sm" onClick={() => panel.open(movie.video!.id)}>Show the movie</Button>}
    <Button size="compact-sm" onClick={() => setSettings(true)}>Settings...</Button>
    <QueueButton label={n ? `Queue ${n}` : 'Queue'} busy={busy} disabled={!n || missing || movie.asks.some(a => a.what !== 'review')} onQueue={f => void make(f)} />
  </div>}>
    <div className={s.fits}><div ref={page} className={s.page} data-alone={!split || undefined} style={{ '--story': `${share}%` } as React.CSSProperties}>
      <div className={s.side}><People movie={movie} /><Brief w={w} onMore={() => setSettings(true)} />{ALL.map(kind => <Members key={kind} w={w} kind={kind} there={there} />)}</div>
      <Story w={w} />
      {split && <Resizer className={s.divider} label="Resize the story" sign={1} reset={innerWidth * STORY / 100} get={() => page.current?.querySelector<HTMLElement>('[data-story]')?.offsetWidth ?? 0}
        set={px => { const whole = page.current?.offsetWidth; if (whole) setShare(Math.max(15, Math.min(65, px / whole * 100))); }} />}
      {split && <Scenes w={w} onAgain={x => void make(false, [x])} />}
    </div></div>
    <Settings w={w} movie={movie} opened={settings} onClose={() => setSettings(false)} />
  </TabView>;
}
