// What a language model is told for a movie, whole: what would be sent now, and what was, with its answers.
import { useEffect, useState } from 'react';
import { Button, call, Dialog, DialogBody, Dropdown, errorText, Hint, SectionTitle, Tag, TextBlock, toastError } from 'comfyshelf';
import { chosenWriter, moviePath, type Writing } from './movies';
import type { Asked, AskedWhole, Movie, What } from './types';
import s from './Movie.module.css';

export const NAMES: Record<What, string> = { movie: 'Write the movie', plan: 'Only the scenes', shots: 'Write the shots', scene: 'Write a scene', change: 'Change', review: 'Look it over', idea: 'Make up a story' };
const when = (t: number) => new Date(t * 1000).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });

function Whole({ said }: { said: Partial<AskedWhole> }) {
  return <div className={s.asks}>
    {said.answer !== undefined && <><SectionTitle as="h4">Answer</SectionTitle>{said.error && <Hint tone="error">{said.error}</Hint>}<TextBlock maxHeight={360}>{said.answer || 'Nothing yet'}</TextBlock></>}
    <SectionTitle as="h4">Instructions</SectionTitle><TextBlock maxHeight={360}>{said.instructions || 'Not kept'}</TextBlock>
    <SectionTitle as="h4">Given with them</SectionTitle><TextBlock maxHeight={360}>{said.text || 'Nothing'}</TextBlock>
  </div>;
}

/** What would be sent, before it is. */
export function AskingButton({ w }: { w: Writing }) {
  const [open, setOpen] = useState(false), [what, setWhat] = useState<What>('plan'), [scene, setScene] = useState<number | null>(null), [said, setSaid] = useState<Partial<AskedWhole>>(), [why, setWhy] = useState<string>();
  const scenes = w.movie?.scenes ?? [], at = scene ?? scenes[0]?.id ?? null, id = w.movie!.id, rev = w.movie!.rev;
  useEffect(() => {
    if (!open) return;
    let here = true;
    void call<AskedWhole>('POST', `${moviePath(id)}/asking`, { what, model: chosenWriter(), scene: what === 'scene' ? at : null, wish: what === 'change' ? '(what you ask for)' : '' })
      .then(x => { if (here) { setSaid(x); setWhy(undefined); } }, e => { if (here) { setSaid(undefined); setWhy(errorText(e)); } });
    return () => { here = false; };
  }, [open, what, at, id, rev]);
  return <><Button size="compact-sm" title="What the language model would be told now" onClick={() => setOpen(true)}>Preview...</Button>
    <Dialog opened={open} onClose={() => setOpen(false)} title="What would be asked" size={860}><DialogBody>
      <div className={s.which}><Dropdown size="xs" w={200} data={(['plan', 'scene', 'change', 'review', 'idea'] as What[]).map(x => ({ value: x, label: x === 'plan' ? NAMES.movie : NAMES[x] }))} value={what} onChange={x => setWhat(x as What)} aria-label="What is asked" />
        {what === 'scene' && scenes.length > 0 && <Dropdown size="xs" w={130} data={scenes.map((x, i) => ({ value: String(x.id), label: `Scene ${i + 1}` }))} value={String(at)} onChange={x => setScene(Number(x))} aria-label="Scene" />}</div>
      {why ? <Hint tone="error">{why}</Hint> : said && <Whole said={said} />}
    </DialogBody></Dialog></>;
}

/** What was sent, and what came back. */
export function AskedButton({ movie, children }: { movie: Movie; children?: (open: () => void) => React.ReactNode }) {
  const [open, setOpen] = useState(false), [all, setAll] = useState<Asked[]>(), [at, setAt] = useState<number | null>(null), [said, setSaid] = useState<AskedWhole>(), now = at ?? all?.[0]?.id ?? null;
  useEffect(() => { if (open) call<Asked[]>('GET', `${moviePath(movie.id)}/asked`).then(setAll).catch(toastError); }, [open, movie.id, movie.rev]);
  useEffect(() => {
    if (!open || now == null) return;
    let here = true;
    void call<AskedWhole>('GET', `${moviePath(movie.id)}/asked/${now}`).then(x => { if (here) setSaid(x); }, toastError);
    return () => { here = false; };
  }, [open, now, movie.id, movie.rev]);
  const nth = (id: number | null) => id == null ? '' : ` ${(movie.scenes.findIndex(x => x.id === id) + 1) || ''}`;
  return <>{children ? children(() => setOpen(true)) : <Button size="compact-sm" title="What the language model was told, and its answers" onClick={() => setOpen(true)}>What was asked...</Button>}
    <Dialog opened={open} onClose={() => setOpen(false)} title="What was asked" size={1020}><DialogBody>
      {all && !all.length && <Hint>Nothing was asked of a language model for this movie yet.</Hint>}
      {!!all?.length && <div className={s.record}>
        <nav aria-label="What was asked">{all.map(x => <button key={x.id} type="button" aria-current={x.id === now ? 'true' : undefined} onClick={() => setAt(x.id)}>
          <b>{x.what === 'scene' ? `Scene${nth(x.scene)}` : NAMES[x.what]}</b>{x.state === 'failed' && <Tag tone="warn">Failed</Tag>}{x.state === 'waiting' && <Tag tone="info">Being written</Tag>}
          <small>{when(x.at)} · {x.model}</small>{x.wish && <small>{x.wish}</small>}</button>)}</nav>
        {said && said.id === now && <Whole said={said} />}</div>}
    </DialogBody></Dialog></>;
}
