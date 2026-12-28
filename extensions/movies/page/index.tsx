// Movies: a story in somebody's own words made into a movie. Each opens in a tab of its own.
import { Button, call, isVideo, openDoc, openTexts, openWork, reading, toastError, type AppDef, type ImageAction, type ImageDetail, type MenuEntry, type PanelSection, type WindowDef, isPicture } from 'comfyshelf';
import { Home } from './Home';
import { begin, beginWith, listPath, nameOf, useVideos } from './movies';
import { MovieView } from './MovieView';
import { closeDefaults, DefaultSettings, openDefaults } from './Settings';
import type { Listed } from './types';

const RECENT = 8;
const start = () => void begin().then(m => openWork('movies', String(m.id), nameOf(m))).catch(toastError);
/** The movies last changed, once they are read. */
const recent = async (): Promise<MenuEntry[]> => {
  const all = await call<Listed[]>('GET', listPath);
  return all.length ? all.slice(0, RECENT).map(m => ({ label: nameOf(m), run: () => openWork('movies', String(m.id), nameOf(m)) })) : [{ h: 'None yet' }];
};
const menu = (): MenuEntry[] => [
  { label: 'New movie', run: start },
  reading('movies.recent', 'Open', recent()),
  { label: 'All movies', run: () => openWork('movies') },
  '-',
  { label: 'Settings for new movies...', run: openDefaults },
  { label: 'Instructions...', run: () => openTexts('movies') },
  '-',
  { label: 'Help', run: () => openDoc('guide/movies') },
];

export const windows: WindowDef[] = [{ name: 'The settings for new movies', View: DefaultSettings, order: 60, close: closeDefaults }];

export const apps: AppDef[] = [{ id: 'movies', label: 'Movies', icon: 'theater', order: 20, menu,
  View: ({ item, turn, rename }) => /^\d+$/.test(item) ? <MovieView key={item} id={Number(item)} rename={rename} home={() => turn('')} open={(id, title) => openWork('movies', String(id), title)} /> : <Home open={(id, title) => turn(String(id), title)} /> }];

export const imageMenu: ImageAction[] = [
  { id: 'movie', label: 'Start a movie with it', order: 60, inside: 'video',
    entry: (it, picked) => isPicture(it.path) ? { label: 'Movie...', title: 'A story in scenes, with who is in the pictures', run: () => beginWith(picked.filter(c => !c.making && !isVideo(c.path))) } : null },
  { id: 'its_movie', label: 'Open its movie', order: 30,
    stands: it => useVideos.getState().open.has(it.id) ? { label: 'A scene of a movie not finished', icon: 'theater' } : null,
    entry: (it, picked) => { const id = picked.length > 1 && picked.includes(it) ? undefined : useVideos.getState().of[it.id]; return id != null ? { label: 'Open its movie', run: () => openWork('movies', String(id)) } : null; } },
];

/** In the side panel of a movie's video: the way to its movie. */
function ItsMovie({ d }: { d: ImageDetail }) {
  const id = useVideos(v => v.of[d.id]);
  return id == null ? null : <Button size="xs" onClick={() => openWork('movies', String(id))}>Open the movie</Button>;
}
export const sections: PanelSection[] = [
  { id: 'movie', title: 'Movie', order: 6, when: d => useVideos.getState().of[d.id] != null, View: ItsMovie },
];
