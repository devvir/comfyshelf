// The story, in its writer's own words, and the language model that makes scenes and shots of it.
import { useEffect, useState } from 'react';
import { ask, Button, Dropdown, Group, Needs, Notice, TextArea, useEvent } from 'comfyshelf';
import { newScene } from './draft';
import { useWriters, type Writing } from './movies';
import s from './Movie.module.css';

const KEPT = 'comfyshelf.movies.writer';  // the language model last chosen on this device

/** How much a language model has written so far, as it writes. */
function useWritten(now: { id: number; job: string | null } | null | undefined): number {
  const [n, set] = useState(0), id = now?.id;
  useEffect(() => set(0), [id]);
  useEvent('prompt.progress', e => { if (e.data.id === id) set(e.data.tokens as number); });
  useEvent('job.progress', e => { if (now?.job && e.data.id === now.job) set((e.data.progress as { value?: number }).value ?? 0); });
  return n;
}

export function Story({ w }: { w: Writing }) {
  const { draft, change, movie } = w, { data: writers } = useWriters(), [chosen, setChosen] = useState<string | null>(() => { try { return localStorage.getItem(KEPT); } catch { return null; } });
  const here = writers?.filter(x => x.here) ?? [], model = here.find(x => x.file === chosen) ?? here[0], writing = !!movie?.writing && movie.writing.scene == null, written = useWritten(movie?.writing);
  const write = async () => {
    if (draft!.scenes.some(x => x.place.trim() || x.shots.some(y => y.text.trim()))
      && !await ask({ title: 'Write the scenes again?', message: 'The scenes there are now will be replaced by new ones. The videos made from them stay in the gallery.', action: 'Write again', danger: true })) return;
    await w.ask('POST', 'direct', { model: model?.file ?? null });
  };
  return <section className={s.story} data-story>
    <header className={s.head}><h3>Story</h3><span className="muted">Any language</span></header>
    <TextArea className={s.tale} autosize={false} value={draft!.story} onChange={v => change({ story: v })} aria-label="Story"
      placeholder={'Paula looks at George, and George pretends not to notice. John comes in and stares at them for a few seconds. "You came," says Paula.'} />
    {!!movie?.note && !writing && <Notice tone="warn">{movie.note}</Notice>}
    <Group gap={6} className={s.write}>
      {here.length > 1 && <Dropdown size="xs" w={230} data={here.map(x => ({ value: x.file, label: x.label }))} value={model?.file ?? null} onChange={v => { setChosen(v); try { if (v) localStorage.setItem(KEPT, v); } catch { /* not kept */ } }} aria-label="Language model" title="The language model that writes the scenes" />}
      <Needs of="movies:writing" />
      <span className={s.space} />
      {!draft!.scenes.length && <Button size="compact-sm" onClick={() => change({ scenes: [newScene()] })}>Add a scene by hand</Button>}
      {writing && <><small className="muted" data-written>{written ? `${written} tokens written` : 'Starting…'}</small><Button size="compact-sm" onClick={() => void w.ask('DELETE', 'direct')}>Stop</Button></>}
      <Button size="compact-sm" tone={draft!.scenes.length ? 'default' : 'primary'} loading={writing} disabled={!model || !draft!.story.trim() || !!movie?.writing} onClick={write}>Write the scenes</Button>
    </Group>
  </section>;
}
