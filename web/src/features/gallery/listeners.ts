// The gallery, its counts and lists read again when images arrive, leave, come back or change elsewhere (another
// tab, another device, a job). A change this page made is shown already (a card that left the filters stays dimmed
// until the gallery is refreshed: settle.ts), so it does not refresh it.
import { refresh } from '../../api/queries';
import { gathered, onEvent } from '../../lib/events';

const again = gathered(() => void refresh.images());  // a scan says many at once: read once
onEvent(['image.arrived', 'image.moved', 'image.gone', 'image.restored', 'image.changed', 'stream.back'], e => { if (!e.mine) again(); });
