// The side panel's commands: the picture's zoom and full screen, and the keys any video player has. Plain arrows are the
// gallery's: the next picture, in the panel or full screen alike.
import type { Command } from '../../app/commands';
import { player, stepFrame } from '../../ui';
import { queryClient } from '../../api/queries';
import { K } from '../../api/keys';
import type { ImageDetail } from '../../api/types';
import { panelSubject, session } from '../../store/session';
import { toggleFull } from '../gallery/actions';
import { detailZoom } from './zoomRef';

const zoom = (how: 'in' | 'out' | 'reset') => () => { const z = detailZoom(); if (!z) return false; z[how](); };
/** With the video shown; a picture leaves the key to the gallery. */
const video = (act: (v: HTMLVideoElement) => unknown) => () => { const v = detailZoom()?.video(); return v ? (act(v), true) : false; };
const frame = (by: 1 | -1) => () => {
  const on = panelSubject(session()), v = detailZoom()?.video();
  const fps = on?.kind === 'image' ? queryClient.getQueryData<ImageDetail>([K.image, on.id])?.fps : null;
  if (!v || !fps) return false;
  stepFrame(v, fps, by);
};

export const commands: Command[] = [
  { id: 'panel.full', label: 'Full screen', area: 'panel', keys: ['F'], run: toggleFull },
  { id: 'panel.zoom_in', label: 'Zoom in', area: 'panel', keys: ['+', '='], run: zoom('in') },
  { id: 'panel.zoom_out', label: 'Zoom out', area: 'panel', keys: ['-'], run: zoom('out') },
  { id: 'panel.zoom_reset', label: 'Whole picture', area: 'panel', keys: ['0'], run: zoom('reset') },
  { id: 'panel.play', label: 'Play or pause', area: 'panel', group: 'Video', keys: ['Space', 'K'], run: video(player.toggle) },
  { id: 'panel.mute', label: 'Sound on or off', area: 'panel', group: 'Video', keys: ['M'], run: video(player.mute) },
  { id: 'panel.back', label: 'A second back', area: 'panel', group: 'Video', keys: ['Shift+ArrowLeft'], run: video(v => player.second(v, -1)) },
  { id: 'panel.forward', label: 'A second forward', area: 'panel', group: 'Video', keys: ['Shift+ArrowRight'], run: video(v => player.second(v, 1)) },
  { id: 'panel.back5', label: 'Five seconds back', area: 'panel', group: 'Video', keys: ['Ctrl+ArrowLeft'], run: video(v => player.seconds(v, -5)) },
  { id: 'panel.forward5', label: 'Five seconds forward', area: 'panel', group: 'Video', keys: ['Ctrl+ArrowRight'], run: video(v => player.seconds(v, 5)) },
  { id: 'panel.frame_back', label: 'A frame back', area: 'panel', group: 'Video', keys: [','], run: frame(-1) },
  { id: 'panel.frame_forward', label: 'A frame forward', area: 'panel', group: 'Video', keys: ['.'], run: frame(1) },
  { id: 'panel.start', label: 'Back to the start', area: 'panel', group: 'Video', keys: ['Home'], run: video(player.start) },
];
