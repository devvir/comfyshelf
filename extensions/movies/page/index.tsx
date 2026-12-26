// Movies: a story in somebody's own words made into a movie. Each opens in a tab of its own.
import { isVideo, openWork, type AppDef, type ImageAction } from 'comfyshelf';
import { Home } from './Home';
import { beginWith, useVideos, waysNow } from './movies';
import { MovieView } from './MovieView';

export const apps: AppDef[] = [{ id: 'movies', label: 'Movies', icon: 'theater', order: 20,
  View: ({ item, turn, rename }) => /^\d+$/.test(item) ? <MovieView key={item} id={Number(item)} rename={rename} home={() => turn('')} /> : <Home open={(id, title) => turn(String(id), title)} /> }];

export const imageMenu: ImageAction[] = [
  { id: 'movie', label: 'Start a movie with it', order: 60, inside: 'video',
    entry: (it, picked) => !isVideo(it.path) && waysNow().length ? { label: 'Movie...', title: 'A story in scenes, with who is in the pictures', run: () => beginWith(picked.filter(c => !c.making && !isVideo(c.path))) } : null },
  { id: 'its_movie', label: 'Open its movie', order: 30,
    entry: (it, picked) => { const id = picked.length > 1 && picked.includes(it) ? undefined : useVideos.getState().of[it.id]; return id != null ? { label: 'Open its movie', run: () => openWork('movies', String(id)) } : null; } },
];
