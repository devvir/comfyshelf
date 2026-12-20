// The Enhance menu's templates: those that work on a picture or a video (Extend, Slower, Smoother motion, Upscale 2×
// for a video). A click opens a window with the settings on the template's box (Apply.tsx), for this file or each
// file chosen; Ctrl or Shift+click queues it as it is. Which templates: their extra.shelf (app/templates.py).
import { client, ok } from '../../api/client';
import { queryClient, refresh } from '../../api/queries';
import type { Applicable, Card } from '../../api/types';
import { isVideo } from '../../lib/format';
import { autoOpenPreview } from '../../store/session';
import { create } from 'zustand';
import { toast, toastError, type MenuEntry, type MenuEvent } from '../../ui';

const KEY = ['applying'];

/** The window's request: the template, and the files it is for (the first one is the card asked on). */
export interface ApplyRequest { path: string; menu: string; it: Card; ids: number[]; opened?: number }
export const useApply = create<{ req: ApplyRequest | null }>()(() => ({ req: null }));

/** The templates, asked once and kept: the menu reads them as it opens. */
export async function applicable(): Promise<Applicable[]> {
  try {
    return await queryClient.ensureQueryData({ queryKey: KEY, staleTime: 600_000, queryFn: () => ok(client.GET('/api/apply')) });
  } catch { return []; }
}

/** The settings on a template's box for a file, and the files it needs that the engine lacks. */
export const settingsOf = (path: string, iid: number) =>
  ok(client.GET('/api/apply/{iid}/settings', { params: { path: { iid }, query: { path } } }));

/** Ctrl or Shift+click: queued at once, unless the engine lacks a file (the window offers it). */
async function quick(req: ApplyRequest, front: boolean) {
  const s = await settingsOf(req.path, req.it.id);
  if (s.missing.length) useApply.setState({ req: { ...req, opened: Date.now() } });
  else await queue(req.path, req.menu, req.ids, front);
}

export async function queue(path: string, menu: string, ids: number[], front: boolean, values: Record<string, unknown> = {}) {
  const r = await ok(client.POST('/api/apply', { body: { path, image_ids: ids, front, values } }));
  toast(`${r.sent} ${menu} job${r.sent === 1 ? '' : 's'} queued${front ? ' at the top' : ''}.${r.skipped ? ` ${r.skipped} file${r.skipped === 1 ? ' was' : 's were'} skipped.` : ''}`);
  if (r.sent) { autoOpenPreview(); refresh.queue(); }
}

/** The menu's entries for this card (and the others chosen with it, of the same kind). */
export function applyEntries(list: Applicable[], it: Card, sel: Card[]): MenuEntry[] {
  const kind = isVideo(it.path) ? 'videos' : 'images';
  const same = sel.filter(c => isVideo(c.path) === (kind === 'videos')).map(c => c.id), many = same.length > 1 && same.includes(it.id);
  return list.filter(t => t.applies_to === kind).map(t => ({
    label: `${t.menu}...`,
    title: 'Ctrl+click: queue now · Shift+click: at the top',
    run: (ev: MenuEvent) => {
      const ids = many ? [it.id, ...same.filter(x => x !== it.id)] : [it.id];
      const req = { path: t.path, menu: t.menu, it, ids };
      if (ev.shiftKey || ev.ctrlKey || ev.metaKey) quick(req, ev.shiftKey).catch(toastError);
      else useApply.setState({ req: { ...req, opened: Date.now() } });
    },
  }));
}
