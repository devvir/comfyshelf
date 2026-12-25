// The commands of the page, and the keys that run them. Each feature with something worth a key has a commands.ts
// exporting `commands` (a list, or a function giving it when it depends on what is installed), found here by its file
// name. A command needs no keys to be there: the Shortcuts window (features/shortcuts) lists them all, and the user
// gives them keys.
//
// What a menu already does is not written again: an entry with an id is the command of that id, run through the menu
// as it stands for what is selected (entries.ts).
import { queryClient, usePref } from '../api/queries';
import { K } from '../api/keys';
import type { Pref } from '../api/types';
import { AREAS, addCommands, comboOf, commands, isChosen, keysKeptBy, keysOf, recording, type Area, type Chosen, type Command } from '../lib/shortcuts';
import { previewActive, previewOpen, session, windowOpen } from '../store/session';
import { ui } from '../store/ui';
import { menuOpen } from '../ui';

export type { Command } from '../lib/shortcuts';

const found = import.meta.glob<{ commands: Command[] | (() => Command[]) }>('../features/*/commands.ts', { eager: true });
for (const m of Object.values(found)) addCommands(() => typeof m.commands === 'function' ? m.commands() : m.commands);

// ---------------------------------------------------------------- the user's keys: one line for each command changed
export const KEYS_SETTING = 'shortcuts.window.keys';
/** "id<tab>keys<tab>keys"; the id alone: no keys. */
export const toLines = (m: Chosen): string[] => [...m].map(([id, keys]) => [id, ...keys].join('\t'));
let last: { of: unknown; map: Chosen } = { of: null, map: new Map() };
function chosen(lines: string[] | undefined): Chosen {
  if (lines !== last.of) last = { of: lines, map: new Map((lines ?? []).map(l => { const [id, ...keys] = l.split('\t'); return [id, keys]; })) };
  return last.map;
}
const kept = () => queryClient.getQueryData<Pref[]>([K.prefs])?.find(p => p.key === KEYS_SETTING)?.value as string[] | undefined;
keysKeptBy(() => chosen(kept()), () => chosen(usePref<string[]>(KEYS_SETTING)));

// ---------------------------------------------------------------- pressing them
const ACTIVE: Record<Area, () => boolean> = {
  window: () => false,  // a window's own (ui's QueueFooter): the page behind it is not asked
  preview: () => previewOpen() && session().preview.active, panel: () => !!session().detail,
  gallery: () => ui().tab === 'gallery', queue: () => ui().tab === 'queue', canvas: () => ui().tab === 'canvas', everywhere: () => true };
const RANKED = [...AREAS].sort((a, b) => a.rank - b.rank);

const inField = (t: EventTarget | null) => t instanceof Element && !!t.closest('input, textarea, select, [contenteditable]');
/** A focused control has keys of its own: Enter and Space press a button, arrows move a slider or a resize handle.
 * A button over the side panel's picture (Next, just clicked) leaves them to the picture. */
function controls(e: KeyboardEvent, area: Area): boolean {
  if (!(e.target instanceof Element) || e.ctrlKey || e.metaKey || e.altKey) return false;
  if (e.key.startsWith('Arrow')) return !!e.target.closest('[role=separator], [role=slider], [role=radiogroup]');
  return (e.key === 'Enter' || e.key === ' ') && !!e.target.closest('button, a, summary, [role=button]') && !(area === 'panel' && e.target.closest('[data-viewer]'));
}

/** Runs the command these keys are for, where the user is. True when one took them. busy: a window, a menu or a list
 * is open, and only the commands that work over it are asked. */
export function runKeys(e: KeyboardEvent, busy: boolean): boolean {
  const combo = recording.on ? null : comboOf(e);
  if (!combo) return false;
  const typing = inField(e.target), mine = commands().filter(c => (!busy || c.also === 'always') && (!typing || c.also) && keysOf(c).includes(combo))
    .sort((a, b) => Number(isChosen(b.id)) - Number(isChosen(a.id)));
  for (const { id: area } of RANKED) {
    if (!ACTIVE[area]()) continue;
    for (const c of mine) {
      if (c.area !== area || controls(e, area) || c.run(e) === false) continue;
      e.preventDefault();
      if (area !== 'preview' && session().preview.active) previewActive(false);  // another area's key: the preview is no longer what is being used
      // the button clicked before keeps no focus, so that Enter and Space go on being the page's
      if (document.activeElement instanceof HTMLElement && document.activeElement.matches('button, a, summary') && (area === 'panel' || e.key.startsWith('Arrow'))) document.activeElement.blur();
      return true;
    }
  }
  return false;
}
export const pageBusy = () => windowOpen() || menuOpen();
