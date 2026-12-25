// What a node shows: the pictures it made in the last run, or the one it loads; and what can be done with a
// picture (ComfyUI's image entries in a node's menu: open, copy, save).
import { copyPicture, type MenuEntry } from '../../ui';
import { canvas, graph, type CanvasState } from './store';

export type Media = { filename: string; subfolder?: string; type?: string };

/** A node's id in the job: the ids of the subgraph instances it is in, then its own ("10:3"). */
export const exec = (st: CanvasState, id: number) => [...st.path, id].join(':');

export const view = (i: Media) =>
  `/api/canvas/view?${new URLSearchParams({ filename: i.filename, subfolder: i.subfolder ?? '', type: i.type ?? 'output' })}`;

/** The pictures a node made in the last run, else the one it loads (a Load Image node's file). */
export function picturesOf(id: number): Media[] {
  const st = canvas(), made = (st.run?.state?.outputs[exec(st, id)] as { images?: Media[] } | undefined)?.images ?? [];
  if (made.length) return made;
  const n = graph().nodes.find(x => x.id === id), v = Array.isArray(n?.widgets_values) ? n!.widgets_values[0] : null;
  if (n?.type === 'LoadImage' && typeof v === 'string' && v) {
    const m = /^(.*?)(?: \[(input|output|temp)\])?$/.exec(v)!, at = m[1].lastIndexOf('/');
    return [{ filename: m[1].slice(at + 1), subfolder: at < 0 ? '' : m[1].slice(0, at), type: m[2] ?? 'input' }];
  }
  return [];
}

function save(i: Media) {
  const a = document.createElement('a');
  a.href = view(i);
  a.download = i.filename;
  a.click();
}

/** The picture entries of a node's menu (none when it shows no picture). */
export function pictureMenu(id: number): MenuEntry[] {
  const pics = picturesOf(id);
  if (!pics.length) return [];
  const first = pics[0];
  return [
    { label: 'Open image', run: () => window.open(view(first), '_blank', 'noopener') },
    { label: 'Copy image', run: () => void copyPicture(view(first)) },
    { label: pics.length > 1 ? `Save images (${pics.length})` : 'Save image', run: () => pics.forEach(save) },
    '-',
  ];
}
