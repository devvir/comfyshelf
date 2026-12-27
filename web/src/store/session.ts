// What lives only while the page is open: the gallery's selection and current card, the side panel,
// which window is open.
import { isPhone } from '../ui/phone';
import { create } from 'zustand';
import type { Card } from '../api/types';
import type { Pin } from '../lib/stack';
import { overlayOpen } from '../ui/organisms/overlay';
import { ui, useUi } from './ui';

/** What the side panel is on. 'current': the gallery's current card, whichever that is (the panel follows the card:
 * there is one "card I am on", not a second copy of it for the panel). An image or a job by id: one opened from
 * elsewhere (the Queue, the live preview). */
export type DetailTarget = { kind: 'current' } | { kind: 'image'; id: number } | { kind: 'task'; id: string } | null;
export type PanelSubject = { kind: 'image'; id: number } | { kind: 'task'; id: string } | null;
/** What a new task starts with when it comes from elsewhere (a picture seen in Explore): the prompt and what the
 * workflow has a place for. */
export type GenFill = { positive: string; negative?: string; settings?: Record<string, string | number>; size?: [number, number]; seed?: number;
  model?: string };  // model: its name as the picture says it; taken when a model here has that name
export type GenSource = { image?: number; prompt?: string; task?: string; images?: number[]; tasks?: string[]; fill?: GenFill; workflow?: string;
  owner?: { id: string; label: string } };  // images/tasks: a batch; workflow: the one to start with (a template: Convert to video)
export interface EnhanceRequest { kind: 'face' | 'hands' | 'people' | 'textures' | 'upscale' | 'all'; it: Card; sel: Card[]; now: 'end' | 'top' | null }
export interface AliasRequest { hashes: string[]; current: string; text: string; save: (alias: string) => Promise<{ alias: string | null }> }

interface Session {
  picked: Set<number>;       // selected cards (ids)
  pickedAll: boolean;        // every image the gallery lists selected, on every page (picked: this page's); another selection ends it
  except: Set<number>;       // with everything selected: the images taken out of it one by one (ids, of any page)
  stale: Set<number>;        // cards changed so they no longer match the filters: dimmed in place until the next refresh
  anchor: number | null;     // where a Shift+click or Shift+arrow range starts (card index)
  current: number | null;    // the outlined card (id): arrows move it, the side panel shows it
  detail: DetailTarget;
  full: boolean;             // the side panel's picture over the whole screen (its buttons and keys still work)
  fullOnly: boolean;         // ...opened straight from the gallery (a double click, F): leaving it goes back to the gallery, with no side panel
  stack: Pin | null;         // the stack pinned over the gallery (lib/stack.ts): its cards are the gallery's for now; Esc unpins
  stackZoom: number | null;  // the pinned stack's card width, once changed (else the gallery's, scaled up)
  gen: GenSource | null;
  enhance: EnhanceRequest | null;
  inspect: { it: Card; sel: Card[] } | null;  // the Inspect window: on this image, or the selection it is in
  compare: { a: Card; b: Card | null } | null;  // two images compared (b: still to pick)
  edit: { attr?: string; images: Card[] } | null;  // attributes being given to images, generated or not (features/attributes/Edit); attr: that one alone
  settings: boolean;
  shortcuts: boolean;        // the Shortcuts window
  settingsPage: string | null;   // the page Settings opens on, once (a notice's button sends you to it)
  alias: AliasRequest | null;
  creating: boolean; // the New task button's window: from what, to what (features/create)
  updates: boolean;  // the Update window
  log: string;     // the bottom panel's open page (a log's id, or 'status' on a phone); '' when closed
  logEngine: string;  // the engine log's engine, on a machine with several ('' the first)
  filters: boolean;          // a phone: the gallery's filters, shown as a sheet
  selecting: boolean;        // a phone: Select mode, where a tap on a card picks it (instead of Ctrl+click)
  clean: boolean;            // the gallery's images one per screen, nothing else (gallery/Clean.tsx)
  // the live preview's box is active (just opened by you, or clicked since, and nothing else done since): Esc, Enter
  // and Space are its. Whether it is open or minimised is kept with the rest of the view (ui.preview)
  preview: { active: boolean };
  previewJob: string | null;  // several jobs running (several cards): the one the live preview was turned to (null: the first)
  set: (p: Partial<Session>) => void;
}

export const useSession = create<Session>()(set => ({
  picked: new Set(), pickedAll: false, except: new Set(), stale: new Set(), anchor: null, current: null, detail: null, full: false, fullOnly: false, stack: null, stackZoom: null,
  gen: null, enhance: null, inspect: null, compare: null, edit: null, settings: false, shortcuts: false, settingsPage: null, filters: false, selecting: false, clean: false, alias: null, creating: false, updates: false, log: '', logEngine: '',
  preview: { active: false }, previewJob: null,
  // another selection: not "all" any more (a few cards taken out of everything, or put back, say so: gallery/actions.ts repick)
  set: p => set('picked' in p && !('pickedAll' in p) ? { ...p, pickedAll: false, except: new Set() } : p.pickedAll === false ? { ...p, except: new Set() } : p),
}));
export const session = () => useSession.getState();

/** The image or job the side panel shows now (null: closed, or nothing to show). */
export const panelSubject = (s: Pick<Session, 'detail' | 'current'> = session()): PanelSubject =>
  s.detail?.kind === 'current' ? (s.current != null ? { kind: 'image', id: s.current } : null) : s.detail;
export function usePanelSubject(): PanelSubject {
  const kind = useSession(s => panelSubject(s)?.kind ?? null), id = useSession(s => panelSubject(s)?.id ?? null);
  return kind === 'image' ? { kind, id: id as number } : kind === 'task' ? { kind, id: id as string } : null;
}

/** Something is open over the page (any window, question or full-screen view: ui's overlayOpen): the page's own keys stay quiet. */
export const windowOpen = () => overlayOpen();  // every window counts itself there (ui's Dialog)

/** The live preview's box, open or minimised: as you left it, also after a reload (minimised stays minimised). */
export const usePreviewOpen = () => useUi(u => u.preview === 'open');
export const previewOpen = () => ui().preview === 'open';
export function openPreview() { ui().set({ preview: 'open' }); session().set({ preview: { active: true } }); }
export function closePreview() { ui().set({ preview: 'closed' }); session().set({ preview: { active: false } }); }
export function autoOpenPreview() { if (ui().preview === '' && !isPhone()) ui().set({ preview: 'open' }); }  // opened by itself, once, and only if you never minimised it: not taking your keys (nor on a phone, where it would lie over most of the page: its button is in the status line)
export function previewActive(active: boolean) { if (session().preview.active !== active) session().set({ preview: { active } }); }

/** The Compare window open on image a, and b beside it (null: b still to pick). */
export const compareWith = (a: Card, b: Card | null = null) => session().set({ compare: { a, b } });
