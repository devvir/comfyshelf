// Short messages at the bottom of the window.
import { notifications } from '@mantine/notifications';
import { errorText } from '../api/client';

export const toast = (message: string) => notifications.show({ message, autoClose: 3500, withCloseButton: false });
export const toastError = (e: unknown) => notifications.show({ message: errorText(e), color: 'red', autoClose: 6000 });

export async function copy(text: unknown, what: string) {
  try { await navigator.clipboard.writeText(String(text)); toast(`${what} copied`); } catch { toast('Copy failed'); }
}
