// A video's menu entry to merge the videos selected with it (two or more) into one.
import type { Card } from '../../api/types';
import { isVideo } from '../../lib/format';
import type { MenuEntry } from '../../ui';
import { openMerge } from './store';

/** Merge these N, for a video among several selected videos; none otherwise. */
export function mergeEntry(it: Card, picked: Card[]): MenuEntry | null {
  if (!picked.includes(it) || !isVideo(it.path)) return null;
  const videos = picked.filter(c => !c.making && isVideo(c.path));
  return videos.length > 1 ? { id: 'image.merge', label: `Merge these ${videos.length}...`, title: 'One video after another', run: () => openMerge(videos) } : null;
}
