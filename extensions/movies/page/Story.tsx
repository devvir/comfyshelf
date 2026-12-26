// The story, in its writer's own words, and the language model that makes scenes and shots of it.
import { useState } from 'react';
import { ask, Button, download, Dropdown, Group, Notice, TextArea } from 'comfyshelf';
import { newScene } from './draft';
import { useWriters, type Writing } from './movies';
import s from './Movie.module.css';

export function Story({ w }: { w: Writing }) {
  const { draft, change, movie } = w, { data: writers } = useWriters(), [chosen, setChosen] = useState<string | null>(null);
  const here = writers?.filter(x => x.here) ?? [], model = here.find(x => x.file === chosen) ?? here[0], writing = !!movie?.writing && movie.writing.scene == null;
  const write = async () => {
    if (draft!.scenes.some(x => x.place.trim() || x.shots.some(y => y.text.trim()))
      && !await ask({ title: 'Write the scenes again?', message: 'The scenes there are now will be replaced by new ones. The videos made from them stay in the gallery.', action: 'Write again', danger: true })) return;
    await w.ask('POST', 'direct', { model: model?.file ?? null });
  };
  return <section className={s.story} data-story>
    <header className={s.head}><h3>Story</h3><span className="muted">Any language</span></header>
    <TextArea className={s.tale} autosize={false} value={draft!.story} onChange={v => change({ story: v })} aria-label="Story"
      placeholder={'Paula looks at George, and George pretends not to notice. John comes in and stares at them for a few seconds. "You came," says Paula.'} />
    {writers && !here.length && <Notice tone="warn" title="No language model is installed">
      Writing the scenes from the story needs a language model. The scenes can also be written by hand.
      <Group mt="xs">{writers.slice(-1).map(x => <Button key={x.file} size="xs" tone="primary" onClick={() => download(x.url, x.folder, x.file)}>Download {x.label}</Button>)}</Group></Notice>}
    {!!movie?.note && !writing && <Notice tone="warn">{movie.note}</Notice>}
    <Group gap={6} className={s.write}>
      {here.length > 1 && <Dropdown size="xs" w={170} data={here.map(x => ({ value: x.file, label: x.label }))} value={model?.file ?? null} onChange={v => setChosen(v)} aria-label="Language model" title="The language model that writes the scenes" />}
      <span className={s.space} />
      {!draft!.scenes.length && <Button size="compact-sm" onClick={() => change({ scenes: [newScene()] })}>Add a scene by hand</Button>}
      {writing && <Button size="compact-sm" onClick={() => void w.ask('DELETE', 'direct')}>Stop</Button>}
      <Button size="compact-sm" tone={draft!.scenes.length ? 'default' : 'primary'} loading={writing} disabled={!model || !draft!.story.trim() || !!movie?.writing} onClick={write}>Write the scenes</Button>
    </Group>
  </section>;
}
