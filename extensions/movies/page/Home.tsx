// The movies of the space, the last changed first.
import { ask, Button, call, Clickable, Hint, IconButton, openTexts, plural, TabView, Text, toastError } from 'comfyshelf';
import { openDefaults } from './Settings';
import { begin, copyOf, moviePath, nameOf, useMovies } from './movies';
import type { Listed } from './types';
import s from './Movie.module.css';

async function drop(m: Listed) {
  if (!await ask({ title: `Delete ${nameOf(m)}?`, message: 'The script will be deleted. The movie and its scenes stay in the gallery.', action: 'Delete', danger: true })) return;
  try { await call('DELETE', moviePath(m.id)); } catch (e) { toastError(e); }
}

export function Home({ open }: { open: (id: number, title: string) => void }) {
  const { data } = useMovies();
  const copy = async (m: Listed) => { try { const made = await copyOf(m.id); open(made.id, nameOf(made)); } catch (e) { toastError(e); } };
  const start = async () => { try { const m = await begin(); open(m.id, nameOf(m)); } catch (e) { toastError(e); } };
  return <TabView keep="movies" tools={<><Text size="sm" c="dimmed">{data ? plural(data.length, 'movie') : 'Loading…'}</Text><span className={s.space} />
    <Button size="compact-sm" title="What new movies start with" onClick={openDefaults}>Settings...</Button>
    <Button size="compact-sm" title="What the language model and the video model are told" onClick={() => openTexts('movies')}>Instructions...</Button>
    <Button size="compact-sm" tone="primary" onClick={start}>New movie</Button></>}>
    {data && !data.length && <Hint>Write a story, say who is in it, and it is made scene by scene and joined.</Hint>}
    <div className={s.list}>{data?.map(m => <div key={m.id} className={s.movie} data-movie={m.id}>
      <Clickable className={s.open} onClick={() => open(m.id, nameOf(m))} aria-label={`Open ${nameOf(m)}`}>
        {m.thumb ? <img className={s.still} src={m.thumb} alt="" loading="lazy" /> : <span className={s.still} />}
        <span className={s.name}>{nameOf(m)}</span>
        <span className={s.says}>{!m.scenes ? 'No scenes yet' : m.done === m.scenes ? plural(m.scenes, 'scene') : `${m.done} of ${plural(m.scenes, 'scene')} made`}</span>
      </Clickable>
      <span className={s.drop}>
        <IconButton icon="copy" label={`Copy ${nameOf(m)}`} tip="A new movie that starts as this one" size={28} iconSize={16} onClick={() => copy(m)} />
        <IconButton icon="trash" label={`Delete ${nameOf(m)}`} size={28} iconSize={16} onClick={() => void drop(m)} /></span>
    </div>)}</div>
  </TabView>;
}
