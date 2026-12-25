// This device: the app installed (a window of its own) and notifications on (Web Push: app/notify.py). The
// service worker (public/sw.js) shows them, and a click on one opens the place it names (/?tab=..., /?tool=...).
import { client, ok } from '../../api/client';
import { goTab, goTool } from '../../app/nav';
import { useSession } from '../../store/session';
import { toast, toastCounted } from '../../ui';

/** Install and notifications need HTTPS (or this machine itself) and a browser that has them. */
export const secure = () => window.isSecureContext;
export const canPush = () => secure() && 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window;
export const installed = () => window.matchMedia('(display-mode: standalone)').matches || (navigator as { standalone?: boolean }).standalone === true;
export const ios = () => /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);

/** The device as people know it: its browser on its system. */
export function deviceName(): string {
  const ua = navigator.userAgent;
  const browser = /Edg\//.test(ua) ? 'Edge' : /Firefox\//.test(ua) ? 'Firefox' : /Chrome\//.test(ua) ? 'Chrome' : /Safari\//.test(ua) ? 'Safari' : 'A browser';
  const system = /Android/.test(ua) ? 'Android' : ios() ? 'iPhone or iPad' : /Windows/.test(ua) ? 'Windows' : /Mac OS/.test(ua) ? 'Mac' : /Linux/.test(ua) ? 'Linux' : 'a device';
  return `${browser} on ${system}${installed() ? ', the app' : ''}`;
}

// ---------------------------------------------------------------- installing
type Prompt = Event & { prompt: () => Promise<void>; userChoice: Promise<{ outcome: string }> };
let offer: Prompt | null = null;
const offerSeen = new Set<() => void>();
window.addEventListener('beforeinstallprompt', e => { e.preventDefault(); offer = e as Prompt; offerSeen.forEach(f => f()); });
window.addEventListener('appinstalled', () => { offer = null; offerSeen.forEach(f => f()); });

export const canInstall = () => !!offer;
export const onOffer = (f: () => void) => { offerSeen.add(f); return () => { offerSeen.delete(f); }; };
export async function install(): Promise<boolean> {
  if (!offer) return false;
  await offer.prompt();
  const { outcome } = await offer.userChoice;
  offer = null;
  offerSeen.forEach(f => f());
  return outcome === 'accepted';
}

// ---------------------------------------------------------------- notifications
let reg: Promise<ServiceWorkerRegistration | null> = Promise.resolve(null);
if (secure() && 'serviceWorker' in navigator) {
  reg = navigator.serviceWorker.register('/sw.js').catch(() => null);
  navigator.serviceWorker.addEventListener('message', e => {
    const d = e.data ?? {};
    const m = d.notify;
    if (m?.many) toastCounted(m.tag, m.title, m.many, m.body ?? '');
    else if (m) toast(m.body ? `${m.title}: ${m.body}` : m.title);
    if (d.open) open(d.open);
  });
}

/** This device's address at its push service, when notifications are on here. */
export async function myEndpoint(): Promise<string | null> {
  const r = await reg;
  return (await r?.pushManager.getSubscription())?.endpoint ?? null;
}

const keyBytes = (b64: string) => {
  const s = atob((b64 + '='.repeat((4 - (b64.length % 4)) % 4)).replace(/-/g, '+').replace(/_/g, '/'));
  return Uint8Array.from(s, ch => ch.charCodeAt(0));
};

/** Notifications on for this device: the browser asks first. Returns what went wrong, or null. */
export async function turnOn(key: string): Promise<string | null> {
  if (!canPush()) return 'This browser cannot show notifications from ComfyShelf.';
  if (await Notification.requestPermission() !== 'granted') return 'Notifications are blocked for ComfyShelf in this browser\'s site settings.';
  const r = await reg;
  if (!r) return 'Notifications could not be turned on. Reload the page and try again.';
  let sub = await r.pushManager.getSubscription();
  if (!sub) sub = await r.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: keyBytes(key) });
  const j = sub.toJSON();
  await ok(client.POST('/api/notify/devices', { body: { endpoint: j.endpoint!, keys: { p256dh: j.keys!.p256dh, auth: j.keys!.auth }, name: deviceName() } }));
  return null;
}

/** Notifications off for this device: the browser forgets its address; the server, the device. */
export async function turnOff(id: number | undefined): Promise<void> {
  const sub = await (await reg)?.pushManager.getSubscription();
  await sub?.unsubscribe();
  if (id != null) await ok(client.DELETE('/api/notify/devices/{id}', { params: { path: { id } } }));
}

// ---------------------------------------------------------------- opening a place: a notification's, or the address's
export function open(url: string) {
  const q = new URL(url, location.origin).searchParams;
  const tool = q.get('tool'), tab = q.get('tab'), settings = q.get('settings');
  if (tool) goTool(tool);
  else if (tab) goTab(tab);
  else if (settings) useSession.getState().set({ settings: true, settingsPage: settings });  // a settings page, by its title
}

if (/[?&](tab|tool|settings)=/.test(location.search)) {
  const url = location.href;
  history.replaceState(history.state, '', location.pathname);  // the address plain again, its history step kept
  open(url);
}
