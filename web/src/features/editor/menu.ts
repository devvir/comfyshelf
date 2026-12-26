// A video's menu entry to open it, or the videos selected with it, in the editor.
import type { Card } from '../../api/types';
import { isVideo } from '../../lib/format';
import { openWork } from '../../app/work';
import { toastError, type MenuEntry } from '../../ui';
import { mediaFor } from './picking';

export function editEntry(it: Card, picked: Card[]): MenuEntry | null {
  if (it.making || !isVideo(it.path)) return null;
  const videos = (picked.includes(it) ? picked : [it]).filter(c => !c.making && isVideo(c.path));
  return {
    id: 'image.edit',
    label: videos.length > 1 ? `Edit these ${videos.length}...` : 'Edit...',
    title: 'In the video editor',
    run: async () => {
      try {
        const media = await mediaFor(videos.map(v => v.id));
        const { startProject } = await import('@reel/editor');  // the editor's code loads when it is first used
        const name = videos.length > 1 ? `${videos.length} videos` : 'Untitled';
        openWork('editor', await startProject({ api: '/api/editor' }, media, name), name);
      } catch (e) {
        toastError(e);
      }
    },
  };
}
