// The film windows open, and the films as the server has them.
import { useQuery } from '@tanstack/react-query';
import { create } from 'zustand';
import { client, ok } from '../../api/client';
import { queryClient } from '../../api/queries';
import type { Applicable, Card } from '../../api/types';
import { isVideo } from '../../lib/format';
import type { MenuEntry } from '../../ui';
import { applicableNow } from '../apply/applying';

/** film: one to go on with; else a new one, of these pictures, by a template (path) that makes scenes. */
export interface FilmRequest { film?: number; path?: string; pictures?: { id: number; thumb: string | null }[]; opened?: number }
export const useFilmWindow = create<{ req: FilmRequest | null }>(() => ({ req: null }));
export const openFilm = (req: FilmRequest) => useFilmWindow.setState({ req: { ...req, opened: Date.now() } });

export const FILMS = 'films';
export const useFilm = (id: number | undefined) => useQuery({ queryKey: [FILMS, id], enabled: id != null, staleTime: 0,
  queryFn: () => ok(client.GET('/api/films/{fid}', { params: { path: { fid: id! } } })) });
export const useFilms = () => useQuery({ queryKey: [FILMS], staleTime: 0, queryFn: () => ok(client.GET('/api/films')) });
export const again = (id?: number) => { void queryClient.invalidateQueries({ queryKey: [FILMS], exact: true }); if (id != null) void queryClient.invalidateQueries({ queryKey: [FILMS, id] }); };

export const makesScenes = (): Applicable[] => applicableNow().filter(t => t.scenes);
/** What a template that makes scenes makes them with, by its menu name: MiniMax H3, 8 steps. */
export const wayOf = (t: Applicable) => /\((.+)\)$/.exec(t.menu)?.[1] ?? t.menu;

/** Scenes with these pictures: an entry for each template that makes them. */
export const filmEntries = (pictures: Card[]): MenuEntry[] => makesScenes().filter(t => pictures.length <= (t.together?.max ?? 1)).map(t => ({
  id: `image.film.${t.path}`, label: `Scenes (${wayOf(t)})...`, title: 'A film: one prompt per scene, joined',
  run: () => openFilm({ path: t.path, pictures: pictures.map(p => ({ id: p.id, thumb: p.thumb })) }) }));

/** The script of the film a video is, or is a scene of. */
export const scenesEntry = (it: Card): MenuEntry | null => it.film != null && isVideo(it.path)
  ? { id: 'image.scenes', label: 'Edit scenes...', title: 'The script of its film', run: () => openFilm({ film: it.film! }) } : null;
