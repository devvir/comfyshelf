// Movies: a story in somebody's own words made into a movie. Each opens in a tab of its own.
import { call, isVideo, openDoc, openTexts, openWork, reading, toastError, type AppDef, type ImageAction, type MenuEntry, type WindowDef } from 'comfyshelf';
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
  View: ({ item, turn, rename }) => /^\d+$/.test(item) ? <MovieView key={item} id={Number(item)} rename={rename} home={() => turn('')} /> : <Home open={(id, title) => turn(String(id), title)} /> }];

export const imageMenu: ImageAction[] = [
  { id: 'movie', label: 'Start a movie with it', order: 60, inside: 'video',
    entry: (it, picked) => !isVideo(it.path) ? { label: 'Movie...', title: 'A story in scenes, with who is in the pictures', run: () => beginWith(picked.filter(c => !c.making && !isVideo(c.path))) } : null },
  { id: 'its_movie', label: 'Open its movie', order: 30,
    stands: it => useVideos.getState().open.has(it.id) ? { label: 'Open its movie', icon: 'theater', run: () => openWork('movies', String(useVideos.getState().of[it.id])) } : null,
    entry: (it, picked) => { const id = picked.length > 1 && picked.includes(it) ? undefined : useVideos.getState().of[it.id]; return id != null ? { label: 'Open its movie', run: () => openWork('movies', String(id)) } : null; } },
];
