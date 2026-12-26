// Library > Films: every film written in the space, the last changed first, with how far it is.
import { client, ok } from '../../api/client';
import { plural } from '../../lib/format';
import { ask, Button, Clickable, Hint, IconButton, TabView, Text, toast, toastError } from '../../ui';
import { applicable } from '../apply/applying';
import { pick } from '../picker/picking';
import { again, makesScenes, openFilm, useFilms } from './store';
import s from './Film.module.css';

async function write() {
  await applicable();
  const t = makesScenes()[0];
  if (!t) return toast('No template makes scenes.');
  const pictures = await pick({ title: 'Choose the characters and places', kind: 'images', many: true, most: t.together?.max });
  if (pictures.length) openFilm({ path: t.path, pictures: pictures.map(p => ({ id: p.id, thumb: p.thumb })) });
}

async function drop(id: number, title: string) {
  if (!await ask({ title: `Delete the script of ${title}?`, message: 'The script will be deleted. The film and its scenes stay in the gallery.', action: 'Delete', danger: true })) return;
  try { await ok(client.DELETE('/api/films/{fid}', { params: { path: { fid: id } } })); again(id); } catch (e) { toastError(e); }
}

export function FilmsView() {
  const { data } = useFilms();
  return <TabView tools={<><Text size="sm" c="dimmed">{data ? plural(data.length, 'film') : 'Loading…'}</Text><span style={{ flex: 1 }} />
    <Button size="compact-sm" tone="primary" onClick={() => void write()}>New film...</Button></>}>
    {data && !data.length && <Hint>A film is several scenes with the same characters, joined into one video.</Hint>}
    <div className={s.list}>{data?.map(f => { const title = f.title || `Film ${f.id}`;
      return <div key={f.id} className={s.film} data-film={f.id}>
        <Clickable className={s.open} onClick={() => openFilm({ film: f.id })} aria-label={`Open ${title}`}>
          {f.thumb ? <img className={s.shot} src={f.thumb} alt="" loading="lazy" /> : <span className={s.shot} />}
          <span className={s.name}>{title}</span>
          <span className={s.says}>{f.video != null && f.done === f.scenes ? plural(f.scenes, 'scene') : `${f.done} of ${f.scenes} scenes made`}{f.failed ? <span className="bad"> · {f.failed} to make again</span> : null}</span>
        </Clickable>
        <span className={s.drop}><IconButton icon="trash" label={`Delete ${title}`} size={28} iconSize={16} onClick={() => void drop(f.id, title)} /></span>
      </div>; })}</div>
  </TabView>;
}
