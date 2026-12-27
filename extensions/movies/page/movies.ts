// The movies as the server has them, and the page's own copy of the one being written, saved as it is typed.
import { useCallback, useEffect, useRef, useState } from 'react';
import { call, createStore, firstReady, onEvent, openArtifact, openWork, panel, setServer, standsChanged, statusOf, toastError, useServer, type Card } from 'comfyshelf';
import { draftOf, identified, merged, sent, type Draft } from './draft';
import type { Ask, Choices, Listed, Maker, Movie, Video, What, Writer } from './types';

const ROOT = '/api/x/movies', CHANGED = 'x.movies.changed';
export const listPath = `${ROOT}/movies`;
/** Movies keeps pictures of its own (a place drawn for a movie, a picture of somebody of a cast): they are not the gallery's. */
export const OWN = { id: 'movies', label: 'Movies' };
export const moviePath = (id: number) => `${listPath}/${id}`;
export const useMovies = () => useServer<Listed[]>(listPath, [CHANGED]);
export const useWriters = () => useServer<Writer[]>(`${ROOT}/writers`, ['download.ended', 'engine.back', 'engine.nodes']);

export const choicesPath = `${ROOT}/choices`, templatesPath = `${ROOT}/templates`, defaultsPath = `${ROOT}/defaults`;
export const useChoices = () => useServer<Choices>(choicesPath, ['texts.changed']).data;
/** The video model a movie is made with, and the way (its steps). */
export function makerOf(all: Choices | undefined, path: string) {
  for (const m of all?.makers ?? []) for (const w of m.ways) if (w.path === path) return { maker: m, way: w };
  return undefined;
}
/** The first of a model's ways that has all it needs here. */
export const readyWay = async (m: Maker) => (await firstReady(m.ways, w => ({ template: w.path })))!;

/** A movie begun with these pictures as its cast. */
export async function begin(pictures: Pick<Card, 'id'>[] = []): Promise<Movie> {
  const { makers } = await call<Choices>('GET', choicesPath), way = await firstReady(makers.flatMap(m => m.ways), w => ({ template: w.path }));
  const m = await call<Movie>('POST', listPath, { pictures: pictures.map(p => p.id), path: way?.path ?? '' });
  setServer(moviePath(m.id), m);
  return m;
}
/** Another movie written as this one is, with nothing made yet. */
export async function copyOf(id: number): Promise<Movie> {
  const m = await call<Movie>('POST', `${moviePath(id)}/copy`);
  setServer(moviePath(m.id), m);
  return m;
}
export const beginWith = (pictures: Card[]) => void begin(pictures).then(m => openWork('movies', String(m.id), nameOf(m))).catch(toastError);
/** A scene's video: in the side panel, or in a window once it is a part of the movie. */
export const showVideo = (v: Video) => v.artifact ? openArtifact(v.id) : panel.open(v.id);
export const nameOf = (m: { title: string }) => m.title || 'Untitled movie';

// Which movie each video of the gallery is, or was made for, for its menu; and the scenes of movies not finished yet, whose cards
// stand for the movie. Both are asked for at once.
interface Videos { of: Record<string, number>; open: number[] }
export const useVideos = createStore<{ of: Record<string, number>; open: Set<number> }>(() => ({ of: {}, open: new Set() }));
let asking: ReturnType<typeof setTimeout> | undefined;
const readVideos = () => { clearTimeout(asking); asking = setTimeout(() => void call<Videos>('GET', `${ROOT}/videos`).then(({ of, open }) => { useVideos.setState({ of, open: new Set(open) }); standsChanged(); }).catch(() => {}), 300); };
onEvent([CHANGED, 'stream.back'], readVideos);
readVideos();

const WAIT = 500;  // after the last key

/** One movie: the server's (its videos, what the model reads...), and the script as it is being written here, saved a
 *  moment after each change. Changed elsewhere (another tab, a language model writing a scene): shown as it is now, with
 *  what was changed here meanwhile (draft.merged). */
export function useMovie(id: number) {
  const { data, error } = useServer<Movie>(moviePath(id), [CHANGED, 'texts.changed']);
  const [draft, setDraft] = useState<Draft | null>(null), [failed, setFailed] = useState<string | null>(null);
  const now = useRef<Draft | null>(null), base = useRef<Draft | null>(null) /* as the server had it when it was last in touch */, rev = useRef(-1), dirty = useRef(false), saving = useRef<Promise<boolean> | null>(null), timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const show = useCallback((d: Draft) => { now.current = d; setDraft(d); }, []);

  /** The server's script, with what was changed here since the one it was changed from. */
  const take = useCallback((m: Movie) => {
    if (m.rev <= rev.current) return;
    const theirs = draftOf(m, now.current), mine = now.current;
    rev.current = m.rev;
    show(mine && base.current && dirty.current ? merged(base.current, mine, theirs) : theirs);
    base.current = theirs;
  }, [show]);
  const latest = useRef<Movie | undefined>(undefined);
  latest.current = data;
  useEffect(() => { if (data && !saving.current) take(data); }, [data, take]);
  /** What the server answered: every view's from now on, unless something newer has come meanwhile. */
  const answered = useCallback((m: Movie) => setServer<Movie>(moviePath(id), now => now && now.rev > m.rev ? now : m), [id]);

  /** What was changed here, on the server. False: it could not be saved. */
  const save = useCallback(async (): Promise<boolean> => {
    clearTimeout(timer.current);
    if (saving.current) await saving.current;
    if (!dirty.current || !now.current) return true;
    const d = now.current, keys = d.scenes.map(s => s.key);
    dirty.current = false;
    const doing = (async () => {
      try {
        const m = await call<Movie>('PUT', moviePath(id), { ...sent(d), rev: rev.current });
        rev.current = m.rev;
        if (now.current) show(identified(now.current, keys, m));
        base.current = draftOf(m, now.current);
        answered(m);
        setFailed(null);
        return true;
      } catch (e) {
        if (statusOf(e) === 409) {
          dirty.current = true;  // changed elsewhere meanwhile: both changes, saved again
          const m = await call<Movie>('GET', moviePath(id));
          take(m); answered(m);
          return true;
        }
        dirty.current = true; setFailed((e as Error).message);
        return false;
      }
    })();
    saving.current = doing;
    const ok = await doing;
    saving.current = null;
    if (latest.current) take(latest.current);  // (came while it was being saved)
    if (dirty.current && ok) timer.current = setTimeout(() => void save(), WAIT);
    return ok;
  }, [id, show, take, answered]);

  const change = useCallback((f: Partial<Draft> | ((d: Draft) => Draft)) => {
    if (!now.current) return;
    show(typeof f === 'function' ? f(now.current) : { ...now.current, ...f });
    dirty.current = true;
    clearTimeout(timer.current);
    timer.current = setTimeout(() => void save(), WAIT);
  }, [save, show]);
  useEffect(() => () => { void save(); }, [save]);  // left before the last change was saved
  useEffect(() => {  // the browser's tab closed or loaded again before it was: sent all the same, with nobody left to hear the answer
    const last = () => {
      if (!dirty.current || !now.current || saving.current) return;
      dirty.current = false;
      void fetch(moviePath(id), { method: 'PUT', keepalive: true, headers: { 'content-type': 'application/json' }, body: JSON.stringify({ ...sent(now.current), rev: rev.current }) });
    };
    addEventListener('pagehide', last);
    return () => removeEventListener('pagehide', last);
  }, [id]);

  /** Asked of the movie once what is written is saved. Its answer is the movie. */
  const ask = useCallback(async <T,>(method: 'POST' | 'DELETE', what: string, body?: unknown, movie: (r: T) => Movie = r => r as unknown as Movie): Promise<T | null> => {
    try {
      do { if (!await save()) return null; } while (dirty.current);  // (again when it was changed elsewhere meanwhile)
      const r = await call<T>(method, `${moviePath(id)}/${what}`, body);
      answered(movie(r));
      return r;
    } catch (e) { toastError(e); return null; }
  }, [id, save, answered]);
  /** Something asked of a language model (server/writer.py): it is taken into the script when it comes. */
  const direct = useCallback((what: What, more: { scene?: number; wish?: string } = {}) => ask<Movie>('POST', 'direct', { what, model: chosenWriter(), ...more }), [ask]);
  const stop = useCallback(() => void ask('DELETE', 'direct'), [ask]);
  return { movie: data, error, draft, change, ask, direct, stop, failed };
}
export type Writing = ReturnType<typeof useMovie>;

const KEPT = 'comfyshelf.movies.writer';  // the language model last chosen on this device
export const chosenWriter = () => { try { return localStorage.getItem(KEPT); } catch { return null; } };
export const chooseWriter = (file: string) => { try { localStorage.setItem(KEPT, file); } catch { /* not kept */ } };
/** What is being written: the whole of it (the plan, a change...), or a scene. */
export const wholeAsk = (asks: Ask[] | undefined) => asks?.find(a => a.scene == null);
export const sceneAsk = (asks: Ask[] | undefined, scene: number | undefined) => scene == null ? undefined : asks?.find(a => a.scene === scene);
