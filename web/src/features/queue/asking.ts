// Jobs asked of the server for files of the library (New task, Convert to video, Enhance, Extend, Inspect): said and
// followed here, once, whatever made them. One file's jobs are in the queue when the server answers; for several files
// it has stored what was asked, and adds their jobs from then on (app/orders).
import { refresh } from '../../api/queries';
import type { Queued } from '../../api/types';
import { plural } from '../../lib/format';
import { autoOpenPreview } from '../../store/session';
import { toast } from '../../ui';

const and = (skipped: number, failed: number, reasons: string[]) =>
  `${skipped ? ` ${skipped} skipped.` : ''}${failed ? ` ${failed} could not be queued. ${reasons.join(' ')}` : ''}`;

/** What the server answered to a request for jobs, told to the user. what: a job of it ("Face job"); of: a file of it
 * ("image"). Whether anything was queued, or is going to be; throws when all of it failed. */
export function asked(r: Queued, what: string, of: string, front: boolean): boolean {
  const top = front ? ' at the top' : '';
  if (!r.sent && !r.adding && r.failed) throw new Error(r.reasons.join(' '));
  toast(r.adding ? `${plural(r.adding, of)} accepted. ${r.adding > 1 ? 'Their' : 'Its'} jobs are being added to the queue${top}.`
    : `${plural(r.sent, what)} queued${top}.${and(r.skipped, r.failed, r.reasons)}`);
  if (r.sent || r.adding) { autoOpenPreview(); refresh.queue(); }
  return r.sent + r.adding > 0;
}

/** Everything asked for is in the queue (order.done): said when some of it is not. */
export function ended(d: { sent: number; skipped: number; failed: number; reasons: string[] }): void {
  if (d.skipped || d.failed) toast(`${plural(d.sent, 'job')} queued.${and(d.skipped, d.failed, d.reasons)}`);
}
