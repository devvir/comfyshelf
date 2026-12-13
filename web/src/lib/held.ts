// A key held with a right click asks for the menu's extra entries (the gallery's Delete, under Move to trash).
// Shift, Ctrl or Alt: whichever the browser lets through. On a Mac, Ctrl with a click is the right click itself,
// so there it is Shift or Option.
const mac = () => /Mac|iPhone|iPad/.test(navigator.platform);

export const heldForMore = (e: { shiftKey: boolean; ctrlKey: boolean; altKey: boolean }) => e.shiftKey || e.altKey || (e.ctrlKey && !mac());
