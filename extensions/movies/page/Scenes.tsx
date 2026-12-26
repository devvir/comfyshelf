// The scenes and their shots, each scene with how it is doing, its video, and what the video model reads of it.
import { useState } from 'react';
import { askText, Button, Clickable, counted, dur, Hint, IconButton, NumberField, panel, SortHandle, Tag, TextArea, TextField, useSortable, WrittenSoFar } from 'comfyshelf';
import { divided, newScene, newShot, type DraftScene } from './draft';
import type { Writing } from './movies';
import type { Member, Scene as Saved, Shot } from './types';
import s from './Movie.module.css';

const STATE: Record<string, string> = { adding: 'Adding to the queue', waiting: 'Waiting', running: 'Being made', done: 'Done', failed: 'Failed', none: 'Not made' };

export function Scenes({ w, onAgain }: { w: Writing; onAgain: (id: number) => void }) {
  const { draft, change, movie } = w, { scenes } = draft!, saved = new Map(movie?.scenes.map(x => [x.id, x]));
  const total = movie?.scenes.reduce((a, x) => a + x.seconds, 0) ?? 0;
  const order = useSortable(scenes.map(x => x.key), keys => change(d => ({ ...d, scenes: keys.flatMap(k => d.scenes.find(x => x.key === k) ?? []) })));
  const set = (key: string, f: (x: DraftScene) => DraftScene | DraftScene[]) => change(d => ({ ...d, scenes: d.scenes.flatMap(x => x.key === key ? f(x) : x) }));
  return <section className={s.right}>
    <header className={s.head}><h3>{scenes.length || ''} {counted(scenes.length, 'Scene')}</h3><span className="muted">{total ? dur(total) : ''}</span></header>
    <ol className={s.scenes}>{order.ids.map((key, i) => { const x = scenes.find(y => y.key === key); return x && <Scene key={key} at={i + 1} x={x} was={x.id != null ? saved.get(x.id) : undefined} cast={draft!.cast} longest={draft!.longest} rows={order.row(key)}
      busy={!!movie?.writing && (movie.writing.scene == null || movie.writing.scene === x.id)} locked={!!movie?.writing} writes={movie?.writing && movie.writing.scene != null && movie.writing.scene === x.id ? movie.writing.id : null} onStop={() => void w.ask('DELETE', 'direct')} handle={<SortHandle {...order.handle(key, `Move scene ${i + 1}`)} />}
      set={f => set(key, f)} onRemove={() => change(d => ({ ...d, scenes: d.scenes.filter(y => y.key !== key) }))} onAgain={onAgain}
      onWrite={wish => void w.ask('POST', 'direct', { scene: x.id, wish })} />; })}</ol>
    <Button size="compact-sm" onClick={() => change(d => ({ ...d, scenes: [...d.scenes, newScene(d.scenes.at(-1)?.place)] }))}>Add scene</Button>
  </section>;
}

function Scene({ at, x, was, cast, longest, rows, handle, busy, locked, writes, onStop, set, onRemove, onAgain, onWrite }: { at: number; x: DraftScene; was?: Saved; cast: Member[]; longest: number; rows: Record<string, unknown>; handle: React.ReactNode;
  busy: boolean; locked: boolean; writes: number | null /* what a language model writes of it now */; onStop: () => void; set: (f: (x: DraftScene) => DraftScene | DraftScene[]) => void; onRemove: () => void; onAgain: (id: number) => void; onWrite: (wish: string) => void }) {
  const [told, setTold] = useState(false), lasts = x.shots.map((_, i) => was?.shots[i]?.lasts ?? 3), long = lasts.reduce((a, b) => a + b, 0) > longest;
  const shot = (i: number, v: Partial<Shot>) => set(y => ({ ...y, shots: y.shots.map((z, k) => k === i ? { ...z, ...v } : z) }));
  const state = was?.stale ? 'Changed since' : busy ? 'Being written' : STATE[was?.state ?? 'none'];
  const again = async () => { const wish = await askText({ title: `Write scene ${at} again`, message: 'A language model writes this scene again. Say what should change.', action: 'Write', input: { label: 'What should change', value: '', multiline: true } }); if (wish != null) onWrite(wish); };
  return <li data-scene={at} {...rows} className={`${s.scene} ${(rows.className as string) ?? ''}`} data-busy={busy || undefined}>
    <div className={s.bar}>{handle}<b>Scene {at}</b>
      <span data-state><Tag tone={was?.stale || was?.state === 'failed' ? 'warn' : was?.state === 'done' ? 'accent' : 'info'} title={was?.error ?? undefined}>{state}</Tag></span>
      <span className="muted">{was ? `${was.seconds} s` : ''}</span>
      <span className={s.who}>{was?.who.map(n => { const m = cast.find(c => c.name === n); return m?.thumb ? <img key={n} src={m.thumb} alt={n} title={n} /> : <small key={n}>{n}</small>; })}</span>
      <span className={s.space} />
      <IconButton icon="auto" label="Write again..." size={28} iconSize={16} disabled={locked || x.id == null} onClick={() => void again()} />
      <IconButton icon="scan" label="Make again" tip="Make again with another seed" size={28} iconSize={16} disabled={!was?.video} onClick={() => onAgain(was!.id)} />
      <IconButton icon="details" label="What the model reads" size={28} iconSize={16} aria-pressed={told} disabled={!was} onClick={() => setTold(!told)} />
      <IconButton icon="trash" label={`Remove scene ${at}`} size={28} iconSize={16} onClick={onRemove} />
    </div>
    <div className={s.told}>
      {was?.video && <Clickable className={s.video} title="Show in the side panel" aria-label={`Scene ${at}'s video`} onClick={() => panel.open(was.video!.id)}><img src={was.video.thumb} alt="" /></Clickable>}
      <div className={s.words}>
        <TextField size="xs" value={x.place} onChange={v => set(y => ({ ...y, place: v }))} placeholder="Place and time: the cafe, at dusk" aria-label={`Place of scene ${at}`} />
        {x.shots.map((y, i) => <div key={i} className={s.shot} data-shot={i + 1}>
          <TextArea className={s.text} minRows={1} maxRows={10} value={y.text} onChange={v => shot(i, { text: v })} aria-label={`Scene ${at}, shot ${i + 1}`}
            placeholder={i ? 'Close-up of George. He looks away.' : 'Wide shot. Paula looks at George.'} />
          <NumberField kind="float" size="xs" w={74} min={1} max={longest} step={0.5} decimalScale={1} suffix=" s" value={y.fixed ? y.seconds ?? '' : ''} placeholder={was ? `${lasts[i]} s` : 'Auto'} data-auto={!y.fixed || undefined}
            onChange={v => shot(i, typeof v === 'number' && v > 0 ? { seconds: v, fixed: true } : { seconds: null, fixed: false })} aria-label={`Length of shot ${i + 1} of scene ${at}`} title="Empty: worked out from the words" />
          <IconButton icon="close" label={`Remove shot ${i + 1}`} size={24} iconSize={14} disabled={x.shots.length < 2} onClick={() => set(z => ({ ...z, shots: z.shots.filter((_, k) => k !== i) }))} />
        </div>)}
        <div className={s.after}><Button size="compact-xs" onClick={() => set(y => ({ ...y, shots: [...y.shots, newShot()] }))}>Add shot</Button>
          {was?.problem && <Hint tone="error">{was.problem}</Hint>}
          {long && x.shots.length > 1 && <Button size="compact-xs" onClick={() => set(y => divided(y, lasts, longest))}>Divide it</Button>}
          {was?.state === 'failed' && was.error && <Hint tone="error">{was.error}</Hint>}</div>
      </div>
    </div>
    {writes != null && <><WrittenSoFar id={writes} /><Button size="compact-xs" onClick={onStop}>Stop</Button></>}
    {told && was && <p className={s.reads} data-reads>{was.told}</p>}
  </li>;
}
