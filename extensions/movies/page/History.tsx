// The script as it was before each change, to go back to.
import { useEffect, useState } from 'react';
import { Button, call, Dialog, DialogBody, Hint, plural, toastError } from 'comfyshelf';
import { moviePath, type Writing } from './movies';
import type { Movie, Version } from './types';
import s from './Movie.module.css';

const when = (t: number) => new Date(t * 1000).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });

export function History({ w, movie, opened, onClose }: { w: Writing; movie: Movie; opened: boolean; onClose: () => void }) {
  const [all, setAll] = useState<Version[]>();
  useEffect(() => { if (opened) call<Version[]>('GET', `${moviePath(movie.id)}/versions`).then(setAll).catch(toastError); }, [opened, movie.id, movie.rev]);
  return <Dialog opened={opened} onClose={onClose} title="Earlier scripts" size={560}>
    <DialogBody>
      <Hint>The script is kept before each change a language model makes and each time it is made. Going back keeps the script there is now too.</Hint>
      {all && !all.length && <Hint>None yet.</Hint>}
      <ol className={s.versions}>{all?.map(v => <li key={v.id} data-version>
        <span className={s.why}>{v.why}</span><span className="muted">{plural(v.scenes, 'scene')} · {when(v.at)}</span>
        <Button size="compact-xs" onClick={async () => { if (await w.ask<Movie>('POST', 'back', { version: v.id })) onClose(); }}>Go back to it</Button></li>)}</ol>
    </DialogBody>
  </Dialog>;
}
