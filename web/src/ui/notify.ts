// Short messages at the bottom of the window.
import { notifications } from '@mantine/notifications';
import { errorText, UNREACHABLE } from '../api/client';

// At most SHOWN at once (main.tsx: Notifications' limit): the newest always shows at once, and the oldest gives way.
// Mantine would hold the new one back until an old one closed, seconds after what it answers.
export const SHOWN = 3;
const shown: string[] = [];
type Opts = Parameters<typeof notifications.show>[0];
function show(o: Opts): string {
  const id = o.id ?? `n-${Date.now()}-${Math.random().toString(36).slice(2)}`;
  if (!shown.includes(id)) {
    while (shown.length >= SHOWN) notifications.hide(shown.shift()!);
    shown.push(id);
  }
  notifications.show({ ...o, id, onClose: n => { const i = shown.indexOf(id); if (i >= 0) shown.splice(i, 1); o.onClose?.(n); } });
  return id;
}

// the server not answering is said once, by the page waiting for it (AccessGate), not by a message for each request
export const toast = (message: string) => { if (message !== UNREACHABLE) show({ message, autoClose: 3500, withCloseButton: false }); };
export const toastError = (e: unknown) => { const message = errorText(e); if (message !== UNREACHABLE) show({ message, color: 'red', autoClose: 6000 }); };
/** A message that counts (many: its title for n, "{n} jobs done"): one toast for its tag, while it shows, with the
 * latest lines. The device's own notifications group the same way (public/sw.js). */
const counting = new Map<string, { n: number; lines: string[]; id: string }>();
export function toastCounted(tag: string, title: string, many: string, body: string) {
  const was = counting.get(tag), n = (was?.n ?? 0) + 1, lines = [body, ...(was?.lines ?? [])].filter(Boolean).slice(0, 4);
  const more = n - lines.length;
  const message = (n > 1 ? many.replace('{n}', String(n)) : title) + (lines.length ? `: ${lines.join(' · ')}` : '') + (more > 0 ? ` · ${more} more` : '');
  const id = was?.id ?? `count-${tag}`;
  counting.set(tag, { n, lines, id });
  const opts = { id, message, autoClose: 6000, withCloseButton: true, onClose: () => counting.delete(tag) };
  if (was) notifications.update(opts); else show(opts);
}

/** A wait said with a spinner, when it lasts more than a moment; the returned function ends it. */
export function working(message: string): () => void {
  let id: string | null = null;
  const t = setTimeout(() => { id = show({ message, loading: true, autoClose: false, withCloseButton: false }); }, 250);
  return () => { clearTimeout(t); if (id) notifications.hide(id); };
}

export async function copy(text: unknown, what: string) {
  try { await navigator.clipboard.writeText(String(text)); toast(`${what} copied`); } catch { toast('Copy failed'); }
}
