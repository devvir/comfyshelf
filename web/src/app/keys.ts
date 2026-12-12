// Keys for the page (windows and menus handle their own). Each feature that takes keys has a keys.ts exporting
// `keys` (a KeysDef), found here by its file name: a new feature's keys are one new file, nothing else changes.
// A key goes to the features in order until one takes it. Ctrl+F is the page's: the tab's own search (find.ts).
import { windowOpen } from '../store/session';
import { menuOpen } from '../ui';
import { findInTab } from './find';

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

/** No modifier that makes a key a shortcut of the browser's or another feature's. */
export const plain = (e: KeyboardEvent) => !e.ctrlKey && !e.metaKey && !e.altKey;

function onKey(e: KeyboardEvent) {
  if (windowOpen() || menuOpen() || dropdownOpen()) return;
  if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && e.key.toLowerCase() === 'f' && findInTab()) { e.preventDefault(); return; }  // even while typing elsewhere
  if (typing(e.target)) return;
  for (const k of KEYS) if (k.onKey(e)) return;
}

// Registered when the page loads, before any window's own listener: an Esc that closes a window is seen
// here while that window is still open, so it doesn't also close the side panel.
window.addEventListener('keydown', onKey, true);
