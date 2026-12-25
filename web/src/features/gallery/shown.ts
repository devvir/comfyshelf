// What the gallery lists, as a sentence names it: it shows one type of file at a time (Type: Images, Videos or All).
import { useParam } from '../../store/ui';

/** "images", "videos", or "files" when the gallery shows both. */
export const shownWord = (kind: string | null | undefined) => kind === 'videos' ? 'videos' : kind === 'all' ? 'files' : 'images';
/** The same for a count: "1 video", "0 images" (without the number). */
export const shownFor = (n: number, kind: string | null | undefined) => n === 1 ? shownWord(kind).slice(0, -1) : shownWord(kind);
export const useShownWord = () => shownWord(useParam('kind', 'images'));
