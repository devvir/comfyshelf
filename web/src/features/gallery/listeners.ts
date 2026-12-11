// The gallery, its counts and lists read again when images arrive, leave, come back or change elsewhere (another
// tab, another device, a job). A change this page made is shown already (a card that left the filters stays dimmed
// until the gallery is refreshed: settle.ts), so it does not refresh it.
//
// An arriving image is the common case, one every few seconds for hours while a queue runs: the gallery's page
// shows it at once (a light read), and the sidebar's counts and the lists of prompts (costly ones in a large
// library) follow at most every few seconds.
import { refresh } from '../../api/queries';
import { gathered, onEvent, spaced } from '../../lib/events';

const again = gathered(() => void refresh.images());  // a scan says many at once: read once
const page = gathered(() => void refresh.arrived());
const around = spaced(() => void refresh.counts(), 8000);
onEvent(['image.gone', 'image.restored', 'image.changed', 'stream.back'], e => { if (!e.mine) again(); });
// a filed image follows each arriving one (the same image, moved into its folder): the same light read
onEvent(['image.arrived', 'image.moved'], e => { if (!e.mine) { page(); around(); } });
// jobs are images not generated yet (app/placeholders.py): queued, started (the live preview), ended
onEvent(['image.queued', 'job.started', 'job.ended'], () => { page(); around(); });
