import type { WindowDef } from '../../app/windows';
import { closeFilm, FilmWindows } from './FilmWindow';

export const window: WindowDef = { name: 'Scenes', order: 22, View: FilmWindows, close: closeFilm };
