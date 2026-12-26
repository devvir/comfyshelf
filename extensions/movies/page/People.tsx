// Who is in the pictures the movie is made from: asked once for each, before a scene is made of it. ComfyShelf cannot tell a
// real person from an invented one.
import { useState } from 'react';
import { Button, call, Dialog, DialogBody, Group, Hint, Notice, plural, setServer, toastError } from 'comfyshelf';
import { moviePath } from './movies';
import type { Movie } from './types';
import s from './Movie.module.css';

export function People({ movie }: { movie: Movie }) {
  const [open, setOpen] = useState(false), [busy, setBusy] = useState<number | null>(null), left = movie.unknown;
  if (!left.length) return null;
  const say = async (id: number, said: 'nobody' | 'agreed') => {
    setBusy(id);
    try { setServer(moviePath(movie.id), await call<Movie>('POST', `${moviePath(movie.id)}/people/${id}`, { said })); } catch (e) { toastError(e); }
    setBusy(null);
  };
  return <>
    <Notice tone="warn"><Group gap={8}><span>Who is in {plural(left.length, 'picture')}?</span><Button size="compact-xs" onClick={() => setOpen(true)}>Answer...</Button></Group></Notice>
    <Dialog opened={open} onClose={() => setOpen(false)} title="Who is in the pictures?" size={560}>
      <DialogBody>
        <Hint>A real person has to agree before a movie is made with them. If somebody has not agreed, take the picture out of the movie.</Hint>
        <ul className={s.people}>{left.map(p => <li key={p.id} data-unknown={p.id}><img src={p.thumb} alt="" />
          <Group gap={6}><Button size="compact-sm" loading={busy === p.id} onClick={() => void say(p.id, 'nobody')}>Nobody real</Button>
            <Button size="compact-sm" disabled={busy === p.id} onClick={() => void say(p.id, 'agreed')}>Real, and they agreed</Button></Group></li>)}</ul>
      </DialogBody>
    </Dialog>
  </>;
}
