// Merge: the videos chosen in the gallery joined into one. Its window opens from the menu of a video among those
// selected, and from the bar under the selection.
import { isVideo, type Card, type ImageAction, type WindowDef } from 'comfyshelf';
import { MergeWindow, open } from './MergeWindow';

const videosOf = (cards: Card[]) => cards.filter(c => !c.making && isVideo(c.path));

export const windows: WindowDef[] = [{ name: 'Merge videos', order: 31, View: MergeWindow }];

export const imageMenu: ImageAction[] = [{
  id: 'merge', label: 'Merge videos', order: 20,
  entry: (it, picked) => {
    const videos = picked.includes(it) && isVideo(it.path) ? videosOf(picked) : [];
    return videos.length > 1 ? { label: `Merge these ${videos.length}...`, title: 'One video after another', run: () => open(videos) } : null;
  },
  button: picked => {
    const videos = videosOf(picked);
    return videos.length > 1 ? { label: `Merge ${videos.length} videos...`, run: () => open(videos) } : null;
  },
}];
