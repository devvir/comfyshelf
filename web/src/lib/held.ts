// A key held with a right click asks for the menu's extra entries (the gallery's Delete, under Move to trash).
// Shift, Ctrl or Alt: whichever the browser lets through. On a Mac, Ctrl with a click is the right click itself,
// so there it is Shift or Option.
const mac = () => /Mac|iPhone|iPad/.test(navigator.platform);

export const heldForMore = (e: { shiftKey: boolean; ctrlKey: boolean; altKey: boolean }) => e.shiftKey || e.altKey || (e.ctrlKey && !mac());

// Whether a key that changes what a click selects (Ctrl, Cmd or Shift) is held, for the styles: html[data-picking].
// With one held a click on a card selects by itself, so the card's Select button stays out of the way.
const mark = (e: { shiftKey: boolean; ctrlKey: boolean; metaKey: boolean }) => {
  const on = e.shiftKey || e.ctrlKey || e.metaKey, root = document.documentElement;
  if (on !== root.hasAttribute('data-picking')) root.toggleAttribute('data-picking', on);
};
for (const type of ['keydown', 'keyup', 'pointermove', 'pointerdown'] as const) window.addEventListener(type, mark, true);  // the pointer too: a key pressed while another window had the keys
window.addEventListener('blur', () => document.documentElement.removeAttribute('data-picking'));
