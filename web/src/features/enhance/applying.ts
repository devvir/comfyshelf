// The Enhance menu's templates: those that work on a picture or a video (Slower, Smoother motion, Upscale 2× for a
// video). One file opens the template on the canvas with the file in it, its settings on its box; Ctrl or Shift+click,
// or several files chosen, queues it as it is for each. Which templates: their extra.shelf (app/templates.py).
import { client, ok } from '../../api/client';
import { queryClient, refresh } from '../../api/queries';
import type { Applicable, Card } from '../../api/types';
import { isVideo } from '../../lib/format';
import { autoOpenPreview } from '../../store/session';
import { toast, toastError, type MenuEntry, type MenuEvent } from '../../ui';
import { openApplied } from '../canvas/actions';

const KEY = ['applying'];

/** The templates, asked once and kept: the menu reads them as it opens. */
export async function applicable(): Promise<Applicable[]> {
  try {
    return await queryClient.ensureQueryData({ queryKey: KEY, staleTime: 600_000, queryFn: () => ok(client.GET('/api/apply')) });
  } catch { return []; }
}

async function queue(path: string, menu: string, ids: number[], front: boolean) {
  const r = await ok(client.POST('/api/apply', { body: { path, image_ids: ids, front } }));
  toast(`${r.sent} ${menu} job${r.sent === 1 ? '' : 's'} queued${front ? ' at the top' : ''}.${r.skipped ? ` ${r.skipped} file${r.skipped === 1 ? ' was' : 's were'} skipped.` : ''}`);
  if (r.sent) { autoOpenPreview(); refresh.queue(); }
}

/** The menu's entries for this card (and the others chosen with it, of the same kind). */
export function applyEntries(list: Applicable[], it: Card, sel: Card[]): MenuEntry[] {
  const kind = isVideo(it.path) ? 'videos' : 'images';
  const same = sel.filter(c => isVideo(c.path) === (kind === 'videos')).map(c => c.id), many = same.length > 1 && same.includes(it.id);
  return list.filter(t => t.applies_to === kind).map(t => ({
    label: many ? t.menu : `${t.menu}...`,
    title: many ? 'Shift+click: at the top' : 'Opens in the canvas · Ctrl+click: queue now · Shift+click: at the top',
    run: (ev: MenuEvent) => {
      const front = ev.shiftKey;
      if (many || front || ev.ctrlKey || ev.metaKey) queue(t.path, t.menu, many ? same : [it.id], front).catch(toastError);
      else void openApplied(it.id, t.path);
    },
  }));
}
