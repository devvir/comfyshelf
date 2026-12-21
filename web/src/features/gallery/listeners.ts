// The gallery, its counts and lists read again when images arrive, leave, come back or change elsewhere (another
// tab, another device, a job). A change this page made is shown already (a card that left the filters stays dimmed
// until the gallery is refreshed: settle.ts), so it does not refresh it.
//
// An arriving image is the common case, one every few seconds for hours while a queue runs: the gallery's page
// shows it at once (a light read), and the sidebar's counts and the lists of prompts (costly ones in a large
// library) follow at most every few seconds.
import { refresh } from '../../api/queries';
import { gathered, onEvent, spaced } from '../../lib/events';
import { useUi } from '../../store/ui';

const again = gathered(() => void refresh.images(), 300, 3000);  // a scan says many at once: read once
const page = gathered(() => void refresh.arrived(), 300, 3000);
const around = spaced(() => void refresh.counts(), 8000);
onEvent(['image.gone', 'image.restored', 'stream.back'], e => { if (!e.mine) again(); });
// images given something elsewhere (an Inspect job's flaws, a job's stars: one a second while a queue runs): the
// gallery's page soon, its counts and lists later
onEvent('image.changed', e => { if (!e.mine) { page(); around(); } });
// a filed image follows each arriving one (the same image, moved into its folder): the same light read
onEvent(['image.arrived', 'image.moved'], e => { if (!e.mine) { page(); around(); } });
// a job that starts is an image being made (app/placeholders.py): its card, the live preview, then the image
onEvent(['image.queued', 'job.started', 'job.ended'], () => { page(); around(); });
// a job that waits is only in the queue. The gallery reads the waiting jobs when "Queued" is on, and only then
// (a job's card is there once the job has been read, a moment after it is queued: read again then)
onEvent(['job.queued', 'jobs.read'], () => { if (useUi.getState().p.queued === '1') page(); around(); });
