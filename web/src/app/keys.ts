// Keys for the page (windows and menus handle their own). What a key does is a command (commands.ts), which the user
// can give other keys. What is left is Esc, which always goes back: each feature with something to close has a keys.ts
// exporting `keys` (a KeysDef), found here by its file name, asked in order until one takes the key.
import { recording } from '../lib/shortcuts';
import { pageBusy, runKeys } from './commands';

export interface KeysDef {
  /** Who is asked first, smallest first: what is on top of the page (a floating preview) before what is under it. */
  order: number;
  /** True when the key was this feature's: nobody else is asked. The feature calls preventDefault itself. */
  onKey(e: KeyboardEvent): boolean;
}

const found = import.meta.glob<{ keys: KeysDef }>('../features/*/keys.ts', { eager: true });
const KEYS: KeysDef[] = Object.values(found).map(m => m.keys).sort((a, b) => a.order - b.order);

const typing = (t: EventTarget | null) => t instanceof Element && !!t.closest('input, textarea, select, [contenteditable]');

/** A dropdown (a select's list, a popover) is open: its keys are its own. */
const dropdownOpen = () => [...document.querySelectorAll('.mantine-Popover-dropdown:not([role=tooltip])')].some(e => e.checkVisibility());  // a tooltip (the same markup) takes no keys

function onKey(e: KeyboardEvent) {
  if (recording.on) return;
  const busy = pageBusy() || dropdownOpen();
  if (runKeys(e, busy) || busy || typing(e.target)) return;
  for (const k of KEYS) if (k.onKey(e)) return;
}

// Registered when the page loads, before any window's own listener: an Esc that closes a window is seen
// here while that window is still open, so it doesn't also close the side panel.
window.addEventListener('keydown', onKey, true);
