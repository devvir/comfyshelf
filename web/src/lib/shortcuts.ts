// Keyboard shortcuts: how keys are read and written ("Ctrl+Shift+E"), what each command answers to, and the
// commands there are. The commands themselves are the features' (features/*/commands.ts, gathered by
// app/commands.ts); the keys the user chose are a setting (shortcuts.window.keys), read where it is kept, never
// copied here.

export type Area = 'window' | 'preview' | 'panel' | 'gallery' | 'queue' | 'canvas' | 'everywhere';

/** The areas keys belong to, as the Shortcuts window lists them. The same keys can do something else in another
 * area: what is in front is asked first (rank, smallest first), Everywhere last. */
export const AREAS: { id: Area; label: string; rank: number }[] = [
  { id: 'everywhere', label: 'Everywhere', rank: 9 }, { id: 'gallery', label: 'Gallery', rank: 3 }, { id: 'panel', label: 'Side panel', rank: 2 },
  { id: 'queue', label: 'Queue', rank: 3 }, { id: 'canvas', label: 'Canvas', rank: 3 }, { id: 'preview', label: 'Live preview', rank: 1 },
  { id: 'window', label: 'Windows that queue', rank: 0 }];

export interface Command {
  id: string;
  label: string;
  area: Area;
  /** Its heading inside the area. */
  group?: string;
  /** The keys it comes with (none: the user can give it some). */
  keys?: string[];
  /** false: nothing for it to do now, and the keys go to whoever is next (another area, the browser). */
  run: (e: KeyboardEvent) => unknown;
  /** typing: also while typing in a field; always: with a window open too. */
  also?: 'typing' | 'always';
}

export const MAC = typeof navigator !== 'undefined' && /Mac|iPhone|iPad/.test(navigator.platform);
const NAMES: Record<string, string> = { ' ': 'Space' };
const ALONE = /^(Control|Shift|Alt|AltGraph|Meta|OS|CapsLock|NumLock|Dead|Process|Unidentified|Escape|Tab)$/;

/** The keys of an event, as they are kept: "Ctrl+Alt+Shift+K". Cmd counts as Ctrl. A letter is itself whatever the
 * case; a sign is the sign typed, wherever the keyboard has it (its Shift is not said: "?" and not "Shift+?").
 * null: only a modifier, or a key that is never a shortcut's (Esc closes, Tab moves on). */
export function comboOf(e: Pick<KeyboardEvent, 'key' | 'code' | 'ctrlKey' | 'metaKey' | 'altKey' | 'shiftKey'> & Partial<Pick<KeyboardEvent, 'getModifierState'>>): string | null {
  const third = !!e.getModifierState?.('AltGraph');  // AltGr types a sign (@ on many keyboards), and Windows says it as Ctrl+Alt
  const ctrl = !third && (e.ctrlKey || e.metaKey), alt = !third && e.altKey, byPlace = /^(?:Key|Digit)(.)$/.exec(e.code ?? '')?.[1];
  let k = e.key;
  // with Alt a Mac types a sign (Option+W: ∑), and with Ctrl or Alt a keyboard of another alphabet its own letter: the key's place says which it is
  if (byPlace && (alt && !ctrl || (ctrl || alt) && !/^[\x20-\x7e]$/.test(k))) k = byPlace;
  if (!k || (ALONE.test(k) && !(k === 'Tab' && ctrl))) return null;
  const letter = k.length === 1 && k.toLowerCase() !== k.toUpperCase();
  const name = NAMES[k] ?? (letter ? k.toUpperCase() : k), shift = e.shiftKey && (letter || name.length > 1);
  return `${ctrl ? 'Ctrl+' : ''}${alt ? 'Alt+' : ''}${shift ? 'Shift+' : ''}${name}`;
}

const SHOWN: Record<string, string> = { ArrowLeft: '←', ArrowRight: '→', ArrowUp: '↑', ArrowDown: '↓', '-': '−' };
/** Keys as a person reads them. */
export const readable = (combo: string) => combo.split(/\+(?!$)/).map(k => MAC && k === 'Ctrl' ? '⌘' : MAC && k === 'Alt' ? '⌥' : SHOWN[k] ?? k).join('+');

// ---------------------------------------------------------------- the commands
const sources: (() => Command[])[] = [];
export const addCommands = (of: () => Command[]) => { sources.push(of); };
/** Every command there is now: some come and go with what is installed (templates, model families). */
export const commands = (): Command[] => sources.flatMap(f => f());

// ---------------------------------------------------------------- the user's keys, over the ones commands come with
export type Chosen = ReadonlyMap<string, string[]>;
const NONE: Chosen = new Map();
let read: () => Chosen = () => NONE, use: () => Chosen = () => NONE;
/** Where the user's keys are kept: read now, and followed by a component. Set once, as the page loads. */
export function keysKeptBy(now: () => Chosen, follow: () => Chosen) { read = now; use = follow; }

const keysIn = (chosen: Chosen, id: string, known?: Command) => chosen.get(id) ?? (known ?? commands().find(c => c.id === id))?.keys ?? [];
/** The keys a command answers to now. */
export const keysOf = (c: Command) => keysIn(read(), c.id, c);
/** The same, for one drawn on the page: its first keys, readable (undefined: it has none). */
export function useKeysOf(): (id: string | undefined) => string | undefined {
  const chosen = use();
  return id => { const k = id ? keysIn(chosen, id)[0] : undefined; return k && readable(k); };
}
export const useChosenKeys = () => use();

/** Whether this event is a command's keys: for a window that takes its own (QueueFooter). */
export function pressed(e: KeyboardEvent, id: string): boolean {
  const combo = comboOf(e);
  return !!combo && keysIn(read(), id).includes(combo);
}

/** Whether the user chose this command's keys: they come before keys another command merely came with. */
export const isChosen = (id: string) => read().has(id);

/** Keys are being recorded (the Shortcuts window): they do nothing else. */
export const recording = { on: false };

/** What the browser does with keys that a page may take over: said before they are taken. */
const BROWSER: Record<string, string> = { 'Ctrl+R': 'reloads the page', F5: 'reloads the page', 'Ctrl+Shift+R': 'reloads the page', 'Ctrl+L': 'goes to the address bar', F6: 'goes to the address bar', 'Ctrl+P': 'prints the page',
  'Ctrl+D': 'bookmarks the page', 'Ctrl+H': 'opens the history', 'Ctrl+J': 'opens the downloads', 'Ctrl+U': 'shows the page source', 'Ctrl+S': 'saves the page', 'Ctrl+O': 'opens a file', 'Ctrl+C': 'copies', 'Ctrl+X': 'cuts', 'Ctrl+V': 'pastes',
  'Ctrl++': 'zooms in', 'Ctrl+=': 'zooms in', 'Ctrl+-': 'zooms out', 'Ctrl+0': 'resets the zoom', F11: 'fills the screen', F12: 'opens the developer tools', 'Ctrl+Shift+I': 'opens the developer tools', 'Alt+ArrowLeft': 'goes back', 'Alt+ArrowRight': 'goes forward' };
export const browserDoes = (combo: string): string | undefined => BROWSER[combo];

/** Keys the browser never gives a page in a tab of its own; the installed app gets them. */
export const browsersOwn = (combo: string) => /^Ctrl\+(Shift\+)?(T|N|W|Tab)$/.test(combo) && !window.matchMedia('(display-mode: standalone)').matches;
