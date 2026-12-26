// The movies as the server has them, and the page's own copy of the one being written, saved as it is typed.
import { useCallback, useEffect, useRef, useState } from 'react';
import { call, createStore, firstReady, onEvent, openWork, setServer, statusOf, templates, toast, toastError, useServer, type Applicable, type Card } from 'comfyshelf';
import { draftOf, identified, sent, type Draft } from './draft';
import type { Listed, Movie, Writer } from './types';

const ROOT = '/api/x/movies', CHANGED = 'x.movies.changed';
export const listPath = `${ROOT}/movies`;
export const moviePath = (id: number) => `${listPath}/${id}`;
export const useMovies = () => useServer<Listed[]>(listPath, [CHANGED]);
export const useWriters = () => useServer<Writer[]>(`${ROOT}/writers`, ['download.ended', 'engine.back', 'engine.nodes']);

/** The templates that make scenes, and what each makes them with ("MiniMax H3, 8 steps"). */
export const waysNow = (): Applicable[] => templates.now().filter(t => t.scenes);
export const wayOf = (t: Applicable) => /\((.+)\)$/.exec(t.menu)?.[1] ?? t.menu;
export function useWays(): Applicable[] {
  const [ways, set] = useState(waysNow);
  useEffect(() => { void templates.read().then(() => set(waysNow())); }, []);
  return ways;
}

/** A movie begun with these pictures as its cast. */
export async function begin(pictures: Pick<Card, 'id'>[] = []): Promise<Movie> {
  await templates.read();
  const way = await firstReady(waysNow(), t => ({ template: t.path }));
  const m = await call<Movie>('POST', listPath, { pictures: pictures.map(p => p.id), path: way?.path ?? '' });
  setServer(moviePath(m.id), m);
  return m;
}
export const beginWith = (pictures: Card[]) => void begin(pictures).then(m => openWork('movies', String(m.id), nameOf(m))).catch(toastError);
export const nameOf = (m: { title: string }) => m.title || 'Untitled movie';

// Which movie each video is, or is a scene of: for the menu of a video, which is built at once.
export const useVideos = createStore<{ of: Record<string, number> }>(() => ({ of: {} }));
let asking: ReturnType<typeof setTimeout> | undefined;
const readVideos = () => { clearTimeout(asking); asking = setTimeout(() => void call<Record<string, number>>('GET', `${ROOT}/videos`).then(of => useVideos.setState({ of })).catch(() => {}), 300); };
onEvent([CHANGED, 'stream.back'], readVideos);
readVideos();

const WAIT = 500;  // after the last key

/** One movie: the server's (its videos, what the model reads...), and the script as it is being written here, saved a
 *  moment after each change. Changed elsewhere (another tab, the language model): shown as it is now, unless this page has
 *  changes of its own on their way, which the server refuses when they were made on an older script. */
export function useMovie(id: number) {
  const { data, error } = useServer<Movie>(moviePath(id), [CHANGED]);
  const [draft, setDraft] = useState<Draft | null>(null), [failed, setFailed] = useState<string | null>(null);
  const now = useRef<Draft | null>(null), rev = useRef(-1), dirty = useRef(false), saving = useRef<Promise<boolean> | null>(null), timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  const show = useCallback((d: Draft) => { now.current = d; setDraft(d); }, []);

  useEffect(() => {
    if (!data || data.rev === rev.current || dirty.current || saving.current || data.rev < rev.current) return;
    rev.current = data.rev;
    show(draftOf(data));
  }, [data, show]);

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
        setServer(moviePath(id), m);
        setFailed(null);
        return true;
      } catch (e) {
        if (statusOf(e) === 409) {
          const m = await call<Movie>('GET', moviePath(id));
          rev.current = m.rev; dirty.current = false;
          show(draftOf(m)); setServer(moviePath(id), m);
          toast((e as Error).message);
        } else { dirty.current = true; setFailed((e as Error).message); }
        return false;
      }
    })();
    saving.current = doing;
    const ok = await doing;
    saving.current = null;
    if (dirty.current && ok) timer.current = setTimeout(() => void save(), WAIT);
    return ok;
  }, [id, show]);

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
      if (!await save()) return null;
      const r = await call<T>(method, `${moviePath(id)}/${what}`, body);
      setServer(moviePath(id), movie(r));
      return r;
    } catch (e) { toastError(e); return null; }
  }, [id, save]);
  return { movie: data, error, draft, change, ask, failed };
}
export type Writing = ReturnType<typeof useMovie>;
