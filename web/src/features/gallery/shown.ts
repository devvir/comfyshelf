// What the gallery lists, as a sentence names it: it shows one type of file at a time (Type: Images, Videos or All).
import { useParam } from '../../store/ui';

/** "images", "videos", or "files" when the gallery shows both. */
export const shownWord = (kind: string | null | undefined) => kind === 'videos' ? 'videos' : kind === 'all' ? 'files' : 'images';
export const useShownWord = () => shownWord(useParam('kind', 'images'));
