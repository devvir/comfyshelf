// The page's reactions to the server's events (lib/events.ts) that belong to no component: each feature's
// listeners.ts, found here by its file name. A new reaction is one new file; nothing else changes.
// The stream itself opens once the page knows who it is for (features/access/identity.ts).
import.meta.glob('../features/*/listeners.ts', { eager: true });  // each registers its own (onEvent) as it loads
