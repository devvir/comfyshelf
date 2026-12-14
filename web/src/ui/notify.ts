// Short messages at the bottom of the window.
import { notifications } from '@mantine/notifications';
import { errorText } from '../api/client';

export const toast = (message: string) => notifications.show({ message, autoClose: 3500, withCloseButton: false });
export const toastError = (e: unknown) => notifications.show({ message: errorText(e), color: 'red', autoClose: 6000 });
/** A wait said with a spinner, when it lasts more than a moment; the returned function ends it. */
export function working(message: string): () => void {
  let id: string | null = null;
  const t = setTimeout(() => { id = notifications.show({ message, loading: true, autoClose: false, withCloseButton: false }); }, 250);
  return () => { clearTimeout(t); if (id) notifications.hide(id); };
}

export async function copy(text: unknown, what: string) {
  try { await navigator.clipboard.writeText(String(text)); toast(`${what} copied`); } catch { toast('Copy failed'); }
}
