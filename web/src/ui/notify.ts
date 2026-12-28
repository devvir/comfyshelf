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
export const toastError = (e: unknown) => { const message = errorText(e); if (message !== UNREACHABLE) show({ id: `error: ${message}`, message, color: 'red', autoClose: 6000 }); };  // (the same reason several times at once: said once)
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

/** The way that still works where the page has no clipboard of its own (opened over plain http from another device). */
function copyOld(text: string): boolean {
  const t = document.createElement('textarea');
  t.value = text; t.readOnly = true; t.style.cssText = 'position:fixed;top:0;left:0;opacity:0';
  document.body.appendChild(t); t.select();
  try { return document.execCommand('copy'); } catch { return false; } finally { t.remove(); }
}

export async function copy(text: unknown, what: string) {
  try { await navigator.clipboard.writeText(String(text)); toast(`${what} copied`); } catch { toast(copyOld(String(text)) ? `${what} copied` : 'Copy failed'); }
}

/** A picture of any kind as a PNG, the one kind every clipboard takes. */
async function asPng(url: string): Promise<Blob> {
  const r = await fetch(url);
  if (!r.ok) throw new Error('The picture could not be read.');
  const blob = await r.blob();
  if (blob.type === 'image/png') return blob;
  const img = new Image(), at = URL.createObjectURL(blob);
  try {
    img.src = at;
    await img.decode();
    const c = document.createElement('canvas');
    c.width = img.naturalWidth; c.height = img.naturalHeight;
    c.getContext('2d')!.drawImage(img, 0, 0);
    return await new Promise<Blob>((ok, bad) => c.toBlob(b => b ? ok(b) : bad(new Error('The picture could not be copied.')), 'image/png'));
  } finally { URL.revokeObjectURL(at); }
}

/** The picture itself to the clipboard, to paste in another app. The clipboard is asked at once with the picture still
 *  on its way: a phone's browser refuses one asked for later, once the tap is over. */
export async function copyPicture(url: string) {
  if (!navigator.clipboard?.write || typeof ClipboardItem === 'undefined')
    return toastError(new Error('The browser copies pictures only from a secure address. Open ComfyShelf through https or on this machine.'));
  try { await navigator.clipboard.write([new ClipboardItem({ 'image/png': asPng(url) })]); toast('Image copied'); }
  catch (e) { toastError(e instanceof DOMException ? new Error('The browser did not allow copying the image.') : e); }
}
