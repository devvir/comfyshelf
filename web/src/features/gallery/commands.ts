// The gallery's commands: moving and selecting, its pages, layers and tabs, and everything the images' menu does, run
// through that menu on the current card or the selection (runImageAction).
import type { Command } from '../../app/commands';
import { known } from '../attributes/api';
import { inMenu } from '../attributes/Edit';
import { lookOnly, queryClient, refresh } from '../../api/queries';
import type { VideoMenuEntry } from '../../api/types';
import { layersOf } from '../../lib/stack';
import { session } from '../../store/session';
import { focusOn, ui } from '../../store/ui';
import { applicableNow, customWays, idOf } from '../apply/applying';
import { CUSTOM, customNow, familiesQuery } from '../convert/menu';
import { measures } from '../similar/similar';
import { openDetail, rate, runImageAction, selectAll, selectCard, selectEverything, setFilters, toggleFull, walk } from './actions';
import { turnPage } from './Toolbar';
import { closeTab, newTab, openTab, useGalleryTabs } from './tabs';
import { galleryItems } from './useGallery';

/** The gallery's layer (one Z value of every stack) up or down; past the ends: all the stacks as they are. */
export function stepLayer(dir: 1 | -1) {
  const u = ui(), layers = layersOf(galleryItems(), u.z);
  if (!layers.length) return;
  const k = u.layer ? layers.indexOf(u.layer) : -1;
  const next = k < 0 ? (dir > 0 ? 0 : layers.length - 1) : k + dir;
  u.set({ layer: next < 0 || next >= layers.length ? null : layers[next] });
}

// a job in the side panel (from the live preview) is not a card: the keys leave it; one in the grid (the image being
// made) is a card like the others
const loose = () => { const d = session().detail; return d?.kind === 'task' && !galleryItems().some(x => x.making === d.id); };
const card = (act: () => unknown) => () => loose() ? false : act();
const at = () => galleryItems().findIndex(x => x.id === session().current);
const current = (act: (i: number) => unknown) => card(() => { const i = at(); return i < 0 ? false : act(i); });
const tab = (by: 1 | -1) => () => { const all = useGalleryTabs.getState().tabs, i = all.findIndex(t => String(t.id) === ui().gtab); openTab(all[(Math.max(0, i) + by + all.length) % all.length].id); };
const size = (by: number) => () => ui().set({ thumb: Math.min(420, Math.max(120, ui().thumb + by)) });

const ARROWS = [['left', 'Left', 'ArrowLeft'], ['right', 'Right', 'ArrowRight'], ['up', 'Up', 'ArrowUp'], ['down', 'Down', 'ArrowDown']] as const;
const HERE: Omit<Command, 'area'>[] = [
  ...ARROWS.map(([dir, label, key]) => ({ id: `gallery.${dir}`, label, group: 'Move and select', keys: [key], run: card(() => walk(dir, false)) })),
  ...ARROWS.map(([dir, label, key]) => ({ id: `gallery.select_${dir}`, label: `Select ${label.toLowerCase()}`, group: 'Move and select', keys: [`Shift+${key}`], run: card(() => walk(dir, true)) })),
  { id: 'gallery.pick', label: 'Select or deselect the current card', group: 'Move and select', keys: ['S'], run: current(i => selectCard(i, { shiftKey: false })) },
  { id: 'gallery.select_all', label: 'Select all on the page', group: 'Move and select', keys: ['Ctrl+A'], run: () => session().detail ? false : selectAll() },
  { id: 'gallery.select_everything', label: 'Select all on every page', group: 'Move and select', keys: ['Ctrl+Shift+A'], run: () => session().detail ? false : selectEverything() },
  { id: 'gallery.open', label: 'Open the side panel', group: 'View', keys: ['Enter'], run: current(i => session().detail ? false : openDetail(i)) },
  { id: 'gallery.full', label: 'Full screen', group: 'View', keys: ['F'], run: current(() => session().detail ? false : toggleFull()) },
  { id: 'gallery.previous_page', label: 'Previous page', group: 'View', keys: ['Ctrl+ArrowLeft'], run: () => turnPage(-1) },
  { id: 'gallery.next_page', label: 'Next page', group: 'View', keys: ['Ctrl+ArrowRight'], run: () => turnPage(1) },
  { id: 'gallery.layer_up', label: 'Layer above', group: 'View', keys: ['PageUp'], run: () => ui().z.length && !session().detail ? stepLayer(1) : false },
  { id: 'gallery.layer_down', label: 'Layer below', group: 'View', keys: ['PageDown'], run: () => ui().z.length && !session().detail ? stepLayer(-1) : false },
  { id: 'gallery.matrix', label: 'Grid or Matrix', group: 'View', keys: ['G'], run: () => focusOn({ mode: ui().mode === 'compare' ? 'gallery' : 'compare' }) },
  { id: 'gallery.larger', label: 'Larger cards', group: 'View', keys: ['+', '='], run: size(20) },
  { id: 'gallery.smaller', label: 'Smaller cards', group: 'View', keys: ['-'], run: size(-20) },
  { id: 'gallery.refresh', label: 'Refresh', group: 'View', keys: ['R'], run: () => { refresh.images(); } },
  { id: 'gallery.clear_filters', label: 'Clear all filters', group: 'View', run: () => setFilters({}, '') },
  { id: 'gallery.new_tab', label: 'New tab', group: 'Tabs', keys: ['Alt+N'], run: newTab },
  { id: 'gallery.close_tab', label: 'Close the tab', group: 'Tabs', keys: ['Alt+W'], run: () => closeTab(+ui().gtab || 1) },
  { id: 'gallery.next_tab', label: 'Next tab', group: 'Tabs', keys: ['Alt+PageDown'], run: tab(1) },
  { id: 'gallery.previous_tab', label: 'Previous tab', group: 'Tabs', keys: ['Alt+PageUp'], run: tab(-1) },
  ...[1, 2, 3, 4, 5].map(n => ({ id: `gallery.stars_${n}`, label: n === 1 ? '1 star' : `${n} stars`, group: 'Stars', keys: [String(n)],
    run: card(() => lookOnly() || !known().some(a => a.id === 'stars') ? false : rate(n)) })),
];

// the images' menu, entry by entry: [id, label, its keys]. A submenu named here opens over the card.
const MENU: [string, [string, string, string?][]][] = [
  ['Image or video', [['new_task', 'New task', 'Space'], ['attributes', 'Attributes', 'A'], ['canvas', 'Open in canvas', 'O'], ['compare', 'Compare', 'C'], ['inspect', 'Inspect', 'I'],
    ['similar', 'Similar...'], ['edit', 'Edit in the video editor', 'Alt+E'], ['merge', 'Merge videos'], ['open_file', 'Open full size'], ['copy_image', 'Copy image', 'Ctrl+C'], ['copy_path', 'Copy file path'],
    ['copy_prompt', 'Copy positive prompt', 'Ctrl+Shift+C'], ['copy_seed', 'Copy seed'], ['copy_hash', 'Copy prompt hash'], ['trash', 'Move to trash, or cancel the job', 'Delete'], ['delete', 'Delete for good', 'Shift+Delete'], ['restore', 'Restore from trash']]],
  ['Enhance', [['enhance', 'Enhance...', 'E'], ['enhance.face', 'Face'], ['enhance.hands', 'Hands'], ['enhance.people', 'People'], ['enhance.textures', 'Textures'], ['enhance.upscale', 'Upscale'],
    ['enhance.all', 'Everything'], ['inpaint', 'Inpaint'], ['retry', 'Retry the last enhancement']]],
  ['Convert to video', [['convert', 'Convert to video...', 'V']]],
  ['Extend', [['extend', 'Extend...', 'X'], ['retry_extension', 'Retry extension'], ['undo_extension', 'Undo extension']]],
  ['Show only', [['only', 'Show only...'], ['only.prompt', 'This exact prompt'], ['only.group', 'This prompt group'], ['only.category', 'This category'], ['only.model', 'This model'], ['only.lora', 'This LoRA'],
    ['only.seed', 'This seed'], ['only.steps', 'These steps and CFG'], ['only.sampler', 'This sampler']]],
];
const action = (id: string, label: string, group: string, key?: string): Command =>
  ({ id: `image.${id}`, label, group, area: 'gallery', keys: key ? [key] : [], run: e => {
    if (loose()) return false;
    if (id === 'copy_image' && window.getSelection()?.toString()) return false;  // text selected: the browser copies it
    return e.repeat ? undefined : runImageAction(`image.${id}`);
  } });

/** With what is installed now: the templates, the families that make videos, the user's workflows and attributes. */
export const commands = (): Command[] => {
  const list = applicableNow(), families = queryClient.getQueryData<VideoMenuEntry[]>(familiesQuery.queryKey) ?? [];
  const of = (t: { path: string }) => idOf(t.path).replace(/^image\./, '');
  const more: Record<string, Command[]> = {
    'Image or video': [...inMenu(known()).map(a => action(`attribute.${a.id}`, a.label, 'Image or video')), ...measures().map(m => action(`similar.${m.id}`, `Similar: ${m.label}`, 'Image or video'))],
    Enhance: list.filter(t => !t.keeps_source && !t.together).map(t => action(of(t), t.menu, 'Enhance')),
    'Convert to video': [...families.map(f => action(`convert.${f.key}`, f.label, 'Convert to video')), ...customNow().filter(w => w.key !== CUSTOM).map(w => action(`convert.${w.key}`, w.label, 'Convert to video')),
      ...list.filter(t => t.together).map(t => action(of(t), t.menu, 'Convert to video'))],
    Extend: [...list.filter(t => t.keeps_source), ...customWays()].map(t => action(of(t), t.family_label && t.label !== t.family_label ? `${t.family_label}: ${t.label ?? t.menu}` : t.label ?? t.menu, 'Extend')),
  };
  return [...HERE.map(c => ({ ...c, area: 'gallery' as const })), ...MENU.flatMap(([group, entries]) => [...entries.map(([id, label, key]) => action(id, label, group, key)), ...more[group] ?? []])];
};
