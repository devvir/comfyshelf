// The bar over every page of Movies, the list and a movie alike: the way to the list, how many movies there are,
// what new movies start with, and a new movie.
import { Button, openTexts, plural, Text, toastError } from 'comfyshelf';
import { openDefaults } from './Settings';
import { begin, nameOf, useMovies } from './movies';
import s from './Movie.module.css';

/** home: goes to the list (none: this is the list). open: shows a movie just begun. */
export function Bar({ home, open }: { home?: () => void; open: (id: number, title: string) => void }) {
  const { data } = useMovies();
  const start = async () => { try { const m = await begin(); open(m.id, nameOf(m)); } catch (e) { toastError(e); } };
  return <>
    <Button size="compact-sm" disabled={!home} onClick={home}>All movies</Button>
    <Text size="sm" c="dimmed">{data ? plural(data.length, 'movie') : 'Loading…'}</Text><span className={s.space} />
    <Button size="compact-sm" title="What new movies start with" onClick={openDefaults}>Settings for new movies...</Button>
    <Button size="compact-sm" title="What the language model and the video model are told" onClick={() => openTexts('movies')}>Instructions...</Button>
    <Button size="compact-sm" tone="primary" onClick={start}>New movie</Button>
  </>;
}
