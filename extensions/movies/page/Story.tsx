// The story, in its writer's own words, and the language model that makes a movie of it.
import { useState } from 'react';
import { Button, Dropdown, Group, IconButton, Needs, Notice, showMenuAt, TextArea, WrittenSoFar } from 'comfyshelf';
import { newScene } from './draft';
import { chooseWriter, chosenWriter, useWriters, wholeAsk, type Writing } from './movies';
import s from './Movie.module.css';

/** What a language model writes, as it writes it, and a way to stop it. */
export function Asked({ id, onStop, says }: { id: number; onStop: () => void; says: string }) {
  return <div className={s.peek} data-asked><div className={s.asked}><b>{says}</b><span className={s.space} /><Button size="compact-xs" onClick={onStop}>Stop</Button></div><WrittenSoFar id={id} fill /></div>;
}
const HERE = { movie: 'Planning the movie', plan: 'Planning the movie', idea: 'Writing the story' } as Record<string, string>;

export function Story({ w }: { w: Writing }) {
  const { draft, change, movie } = w, { data: writers } = useWriters(), [chosen, setChosen] = useState(chosenWriter);
  const here = writers?.filter(x => x.here) ?? [], model = here.find(x => x.file === chosen) ?? here.find(x => !x.cloud), whole = wholeAsk(movie?.asks), mine = whole && HERE[whole.what] ? whole : undefined;
  const told = !!draft!.story.trim(), free = !!model && !movie?.asks.length;
  return <section className={s.story} data-story>
    <header className={s.head}><h3>Story</h3><span className="muted">Any language</span><span className={s.space} />
      <Button size="compact-xs" disabled={!free} title={told ? 'A fuller story from this one' : 'A story made up for you'} onClick={() => void w.direct('idea')}>{told ? 'Improve' : 'Surprise me'}</Button></header>
    <TextArea className={s.tale} autosize={false} value={draft!.story} onChange={v => change({ story: v })} aria-label="Story"
      placeholder={'Paula looks at George, and George pretends not to notice. John comes in and stares at them for a few seconds. "You came," says Paula.'} />
    {mine && <Asked id={mine.id} onStop={w.stop} says={HERE[mine.what]} />}
    {!!movie?.note && !whole && <Notice tone="warn">{movie.note}</Notice>}
    <Group gap={6} className={s.write}>
      {here.length > 1 && <Dropdown size="xs" w={230} data={here.map(x => ({ value: x.file, label: x.label }))} value={model?.file ?? null} onChange={v => { setChosen(v); chooseWriter(v); }} aria-label="Language model" title="The language model that writes" />}
      {writers && !here.length && <Needs of="movies:writing" />}
      <span className={s.space} />
      {!draft!.scenes.length && <Button size="compact-sm" onClick={() => change({ scenes: [newScene()] })}>Add a scene by hand</Button>}
      <Group gap={2}>
        <Button size="compact-sm" tone={draft!.scenes.length ? 'default' : 'primary'} loading={!!mine && mine.what !== 'idea'} disabled={!free || !told} onClick={() => void w.direct('movie')}>Write the movie</Button>
        <IconButton icon="more" size={26} iconSize={14} label="Other ways to write" disabled={!free || !told} onClick={e => showMenuAt(e.currentTarget, [
          { label: 'Only the scenes, without shots', run: () => void w.direct('plan') },
          { label: 'The whole movie', run: () => void w.direct('movie') }])} />
      </Group>
    </Group>
  </section>;
}
