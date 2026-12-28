// The kinds of file the gallery holds, on the page: a picture, a video, and what an extension adds (a 3D model). The
// server has the same list (app/kinds.py). A kind is told by a file's ending, says what one of them is called, and may
// bring its own way of showing a file. An extension adds kinds by exporting `kinds` (PageKind[]).
import type { ComponentType } from 'react';
import { point } from './points';

export interface PageKind {
  id: string;        // the gallery's filter, and what the server calls it: 'videos'
  one: string;       // one of them, in a sentence: 'video'
  ext: string[];     // its files' endings, in lower case: ['.mp4', '.webm']
  mark?: string;     // a short sign over its cards, to tell them from pictures: '▶'
  /** How a file of this kind is shown in the side panel and over the whole screen, in place of the picture or the
   *  player. file: its address. Without one, its thumbnail is shown. */
  View?: ComponentType<{ file: string; thumb: string; alt: string; full: boolean }>;
  /** What New task opens with to make one of them, by what it is made from: { image: 'kind:i2m' }. The top bar's New
   *  task then offers the kind under "To", for those. */
  from?: Partial<Record<'text' | 'image' | 'video', string>>;
}

const OWN: PageKind[] = [
  { id: 'images', one: 'image', ext: ['.png'] },
  { id: 'videos', one: 'video', ext: ['.mp4', '.webm', '.mov', '.mkv'], mark: '▶' },
];
export const kinds = point<PageKind>('kinds', OWN);

const ending = (path: string | null | undefined) => { const m = /\.[a-z0-9]+$/i.exec(path ?? ''); return m ? m[0].toLowerCase() : ''; };
/** The kind a file is of, by its name. A file of no kind in the list is shown as a picture is. */
export const kindOf = (path: string | null | undefined): PageKind => { const e = ending(path); return kinds.all().find(k => k.ext.includes(e)) ?? OWN[0]; };
/** A picture: what is enhanced, edited, compared and made into a video. Not a video, and not a kind an extension added. */
export const isPicture = (path: string | null | undefined) => kindOf(path).id === 'images';
/** What a file is, as a label starts: 'Image', 'Video'. */
export const titleOf = (path: string | null | undefined) => kindOf(path).one.replace(/^./, c => c.toUpperCase());
