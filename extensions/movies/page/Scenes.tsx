// The scenes and their shots, each scene with how it is doing, its video, and what the video model reads of it. Over them,
// what can be asked of a language model for all of them: a change, a look over it, and the way back.
import { useState } from 'react';
import { askText, Button, call, Clickable, counted, dur, Hint, IconButton, NumberField, pick, plural, setServer, SortHandle, Tag, TextArea, TextField, toastError, useSortable } from 'comfyshelf';
import { Camera } from './Camera';
import { divided, newScene, newShot, type DraftScene } from './draft';
import { AskedButton } from './Asked';
import { History } from './History';
import { moviePath, sceneAsk, showVideo, useWriters, wholeAsk, type Writing, OWN } from './movies';
import { Asked } from './Story';
import type { Member, Movie, Scene as Saved, Shot } from './types';
import s from './Movie.module.css';

const STATE: Record<string, string> = { adding: 'Adding to the queue', waiting: 'Waiting', running: 'Being made', done: 'Done', failed: 'Failed', none: 'Not made' };
const blank = (x: DraftScene) => !x.shots.some(y => y.text.trim());

export function Scenes({ w, onAgain }: { w: Writing; onAgain: (id: number) => void }) {
  const { draft, change, movie } = w, { scenes } = draft!, saved = new Map(movie?.scenes.map(x => [x.id, x]));
  const total = movie?.scenes.reduce((a, x) => a + (x.shots.some(y => y.text.trim()) ? x.seconds : x.planned ?? 0), 0) ?? 0, wanted = draft!.brief.seconds;
  const whole = wholeAsk(movie?.asks), all = !!whole && whole.what !== 'review' && whole.what !== 'idea';
  const order = useSortable(scenes.map(x => x.key), keys => change(d => ({ ...d, scenes: keys.flatMap(k => d.scenes.find(x => x.key === k) ?? []) })));
  const set = (key: string, f: (x: DraftScene) => DraftScene | DraftScene[]) => change(d => ({ ...d, scenes: d.scenes.flatMap(x => x.key === key ? f(x) : x) }));
  return <section className={s.right}>
    <header className={s.head}><h3>{scenes.length || ''} {counted(scenes.length, 'Scene')}</h3><span className="muted">{total ? dur(total) : ''}{total && wanted ? ` of about ${dur(wanted)}` : ''}</span></header>
    <Whole w={w} />
    <ol className={s.scenes}>{order.ids.map((key, i) => { const x = scenes.find(y => y.key === key), ask = sceneAsk(movie?.asks, x?.id); return x && <Scene key={key} at={i + 1} x={x} was={x.id != null ? saved.get(x.id) : undefined} cast={draft!.cast} longest={draft!.longest} rows={order.row(key)}
      busy={all || !!ask} locked={!!whole || !!ask} writes={ask?.id ?? null} onStop={w.stop} handle={<SortHandle {...order.handle(key, `Move scene ${i + 1}`)} />}
      set={f => set(key, f)} onRemove={() => change(d => ({ ...d, scenes: d.scenes.filter(y => y.key !== key) }))} onAgain={onAgain}
      onWrite={wish => void w.direct('scene', { scene: x.id, wish })} />; })}</ol>
    <Button size="compact-sm" onClick={() => change(d => ({ ...d, scenes: [...d.scenes, newScene(d.scenes.at(-1)?.place)] }))}>Add scene</Button>
  </section>;
}

/** What is asked for the whole script. */
function Whole({ w }: { w: Writing }) {
  const { draft, movie } = w, { data: writers } = useWriters(), [wish, setWish] = useState(''), [history, setHistory] = useState(false);
  const asks = movie?.asks ?? [], whole = wholeAsk(asks), free = !asks.length && !!writers?.some(x => x.here), bare = draft!.scenes.filter(blank).length, written = bare < draft!.scenes.length;
  const ask = async (text: string) => { if (text.trim() && await w.direct('change', { wish: text })) setWish(''); };
  const aside = async (at: number) => { try { setServer(moviePath(movie!.id), await call<Movie>('DELETE', `${moviePath(movie!.id)}/review/${at}`)); } catch (e) { toastError(e); } };
  const nth = (scene: number | null) => scene == null ? 0 : (movie?.scenes.findIndex(x => x.id === scene) ?? -1) + 1, found = movie?.review;
  return <div className={s.whole}>
    <form className={s.ask} onSubmit={e => { e.preventDefault(); void ask(wish); }}>
      <TextField size="xs" className={s.wish} value={wish} onChange={setWish} disabled={!written} placeholder="Make it funnier. Add a dog. Shorter." aria-label="What should change" />
      <Button size="compact-sm" type="submit" loading={whole?.what === 'change'} disabled={!free || !written || !wish.trim()}>Change</Button>
      <Button size="compact-sm" loading={whole?.what === 'review'} disabled={!free || !written} title="A language model says what could be better" onClick={() => void w.direct('review')}>Look it over</Button>
      {bare > 0 && <Button size="compact-sm" tone="primary" disabled={!free} onClick={() => void w.direct('shots')}>Write {bare === draft!.scenes.length ? 'the shots' : `${plural(bare, 'scene')} more`}</Button>}
      <IconButton icon="undo" label="Undo" tip={movie?.back ? `Undo. ${movie.back}` : 'Nothing to undo'} size={28} iconSize={16} disabled={!movie?.back} onClick={() => void w.ask('POST', 'back', {})} />
      <IconButton icon="queued" label="Earlier scripts" size={28} iconSize={16} onClick={() => setHistory(true)} />
      {movie && <AskedButton movie={movie}>{open => <IconButton icon="log" label="What was asked" size={28} iconSize={16} onClick={open} />}</AskedButton>}
    </form>
    {whole?.what === 'change' && <Asked id={whole.id} onStop={w.stop} says="Changing the script" />}
    {whole?.what === 'review' && <Asked id={whole.id} onStop={w.stop} says="Looking it over" />}
    {found && !whole && (found.length ? <div className={s.found} data-found>
      <div className={s.asked}><b>{plural(found.length, 'thing')} to look at</b><span className={s.space} />
        <Button size="compact-xs" disabled={!free} onClick={() => void w.direct('change', { wish: found.map(x => `${x.scene != null ? `Scene ${nth(x.scene)}: ` : ''}${x.fix || x.wrong}`).join('\n') })}>Fix all</Button>
        <Button size="compact-xs" onClick={() => void aside(-1)}>Put aside</Button></div>
      <ul>{found.map((x, i) => <li key={i}><span>{x.scene != null && <b>Scene {nth(x.scene)}. </b>}{x.wrong} {x.fix && <span className="muted">{x.fix}</span>}</span>
        <Button size="compact-xs" disabled={x.scene != null ? !!whole || !!sceneAsk(asks, x.scene) : !free} aria-label={`Fix: ${x.wrong}`} onClick={async () => { if (await (x.scene != null ? w.direct('scene', { scene: x.scene, wish: x.fix || x.wrong }) : w.direct('change', { wish: x.fix || x.wrong }))) await aside(i); }}>Fix</Button>
        <IconButton icon="close" label={`Put aside: ${x.wrong}`} size={22} iconSize={13} onClick={() => void aside(i)} /></li>)}</ul></div>
      : <div className={s.found}><div className={s.asked}><b>Nothing to change was found.</b><span className={s.space} /><Button size="compact-xs" onClick={() => void aside(-1)}>Close</Button></div></div>)}
    {movie && <History w={w} movie={movie} opened={history} onClose={() => setHistory(false)} />}
  </div>;
}

function Scene({ at, x, was, cast, longest, rows, handle, busy, locked, writes, onStop, set, onRemove, onAgain, onWrite }: { at: number; x: DraftScene; was?: Saved; cast: Member[]; longest: number; rows: Record<string, unknown>; handle: React.ReactNode;
  busy: boolean; locked: boolean; writes: number | null /* what a language model writes of it now */; onStop: () => void; set: (f: (x: DraftScene) => DraftScene | DraftScene[]) => void; onRemove: () => void; onAgain: (id: number) => void; onWrite: (wish: string) => void }) {
  const [told, setTold] = useState(false), lasts = x.shots.map((_, i) => was?.shots[i]?.lasts ?? 3), long = lasts.reduce((a, b) => a + b, 0) > longest, bare = blank(x);
  const [thumb, setThumb] = useState<{ id: number; thumb: string } | null>(null);  // of the first picture chosen here, until the server says it
  const shot = (i: number, v: Partial<Shot>) => set(y => ({ ...y, shots: y.shots.map((z, k) => k === i ? { ...z, ...v } : z) }));
  const state = was?.stale ? 'Changed since' : busy ? 'Being written' : bare ? 'No shots yet' : STATE[was?.state ?? 'none'];
  const fresh = was?.state === 'done' && !was.stale;  // it has the video of what is written
  const again = async () => { const wish = await askText({ title: `Write scene ${at} again`, message: 'A language model writes this scene again. Say what should change, or leave it empty for a better one.', action: 'Write', input: { label: 'What should change', value: '', multiline: true } }); if (wish != null) onWrite(wish); };
  const still = async () => { const [c] = await pick({ title: `Choose the first picture of scene ${at}`, kind: 'images', own: OWN, many: false }); if (c) { setThumb({ id: c.id, thumb: c.thumb }); set(y => ({ ...y, still: c.id })); } };
  const seen = x.still == null ? null : thumb?.id === x.still ? thumb.thumb : was?.still_thumb;
  return <li data-scene={at} {...rows} className={`${s.scene} ${(rows.className as string) ?? ''}`} data-busy={busy || undefined}>
    <div className={s.bar}>{handle}<b>Scene {at}</b>
      <span data-state><Tag tone={was?.stale || was?.state === 'failed' ? 'warn' : was?.state === 'done' ? 'accent' : 'info'} title={was?.error ?? undefined}>{state}</Tag></span>
      <span className="muted">{was ? bare ? was.planned ? `About ${was.planned} s` : '' : `${was.seconds} s` : ''}</span>
      <span className={s.who}>{was?.who.map(n => { const m = cast.find(c => c.name === n); return m?.thumb ? <img key={n} src={m.thumb} alt={n} title={n} /> : <small key={n}>{n}</small>; })}</span>
      <span className={s.space} />
      <IconButton icon="auto" label="Write again..." size={28} iconSize={16} disabled={locked || x.id == null || bare} onClick={() => void again()} />
      <IconButton icon="scan" label={fresh ? 'Make again' : 'Make this scene'} tip={fresh ? 'Only this scene, with another seed' : 'Only this scene'} size={28} iconSize={16} disabled={!was || bare || locked || !!was.problem || was.state === 'adding'} onClick={() => onAgain(was!.id)} />
      <IconButton icon="details" label="What the model reads" size={28} iconSize={16} aria-pressed={told} disabled={!was} onClick={() => setTold(!told)} />
      <IconButton icon="trash" label={`Remove scene ${at}`} size={28} iconSize={16} onClick={onRemove} />
    </div>
    <div className={s.told}>
      {was?.video && <Clickable className={s.video} data-old={was.old || undefined} title={was.old ? 'The video before' : 'Show the video'} aria-label={`Scene ${at}'s video`} onClick={() => showVideo(was.video!)}><img src={was.video.thumb} alt="" /></Clickable>}
      <div className={s.words}>
        <TextField size="xs" value={x.place} onChange={v => set(y => ({ ...y, place: v }))} placeholder="Place and time: the cafe, at dusk" aria-label={`Place of scene ${at}`} />
        <TextArea size="xs" minRows={1} maxRows={6} value={x.about} onChange={v => set(y => ({ ...y, about: v }))} placeholder="What happens" aria-label={`What happens in scene ${at}`} title="For the language model that writes the shots. The video model does not read it" />
        <TextArea size="xs" minRows={1} maxRows={6} value={x.around} onChange={v => set(y => ({ ...y, around: v }))} placeholder="Around them: students and teachers walk past" aria-label={`Around scene ${at}`} title="Who and what else is there, said in every shot" />
        {x.shots.map((y, i) => <div key={i} className={s.shot} data-shot={i + 1}>
          <div className={s.text}><TextArea minRows={1} maxRows={10} value={y.text} onChange={v => shot(i, { text: v })} aria-label={`Scene ${at}, shot ${i + 1}`}
            placeholder={i ? 'George looks away.' : 'Paula looks at George. "You came," she says.'} />
            <Camera shot={y} first={!i} name={`shot ${i + 1} of scene ${at}`} set={v => shot(i, v)} /></div>
          <NumberField kind="float" size="xs" w={74} min={1} max={longest} step={0.5} decimalScale={1} suffix=" s" value={y.fixed ? y.seconds ?? '' : ''} placeholder={was ? `${lasts[i]} s` : 'Auto'} data-auto={!y.fixed || undefined}
            onChange={v => shot(i, typeof v === 'number' && v > 0 ? { seconds: v, fixed: true } : { seconds: null, fixed: false })} aria-label={`Length of shot ${i + 1} of scene ${at}`} title="Empty: worked out from the words" />
          <IconButton icon="close" label={`Remove shot ${i + 1}`} size={24} iconSize={14} disabled={x.shots.length < 2} onClick={() => set(z => ({ ...z, shots: z.shots.filter((_, k) => k !== i) }))} />
        </div>)}
        <div className={s.after}>
          {bare && !!x.about.trim() && <Button size="compact-xs" tone="primary" disabled={locked || x.id == null} onClick={() => onWrite('')}>Write the shots</Button>}
          <Button size="compact-xs" onClick={() => set(y => ({ ...y, shots: [...y.shots, newShot()] }))}>Add shot</Button>
          {x.still == null ? <Button size="compact-xs" title="The picture this scene starts from" onClick={() => void still()}>First picture...</Button>
            : <span className={s.firstPicture}><Clickable title="Another first picture" aria-label={`First picture of scene ${at}`} onClick={() => void still()}>{seen ? <img src={seen} alt="" /> : 'First picture'}</Clickable>
              <IconButton icon="close" label="No first picture" size={20} iconSize={12} onClick={() => set(y => ({ ...y, still: null }))} /></span>}
          {!bare && was?.problem && <Hint tone="error">{was.problem}</Hint>}
          {long && x.shots.length > 1 && <Button size="compact-xs" onClick={() => set(y => divided(y, lasts, longest))}>Divide it</Button>}
          {was?.state === 'failed' && was.error && <Hint tone="error">{was.error}</Hint>}
          {!was?.problem && was?.advice && <Hint>{was.advice}</Hint>}</div>
      </div>
    </div>
    {writes != null && <Asked id={writes} onStop={onStop} says={`Writing scene ${at}`} />}
    {told && was && <div className={s.reading}>
      <div className={s.asked}><b>What the model reads</b>{x.own != null && <Tag tone="info">Your words</Tag>}<span className={s.space} />
        <label className={s.seed}><span title="The same seed and the same script make the same video">Seed</span><NumberField kind="int" size="xs" w={150} min={0} value={x.seed ?? was.seed} onChange={v => typeof v === 'number' && v >= 0 && set(y => ({ ...y, seed: v }))} aria-label={`Seed of scene ${at}`} /></label>
        <Button size="compact-xs" disabled={x.own == null} title="Worked out from the script again" onClick={() => set(y => ({ ...y, own: null }))}>Reset</Button></div>
      <TextArea size="xs" minRows={3} maxRows={24} value={x.own ?? was.told} onChange={v => set(y => ({ ...y, own: v }))} aria-label={`What the model reads of scene ${at}`} data-reads /></div>}
  </li>;
}
