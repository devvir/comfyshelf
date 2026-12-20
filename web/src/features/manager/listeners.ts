// The engine's build, followed by the server (it is another process): its state and the engine's read again when it
// moves on or ends, on every page that shows them.
import { K } from '../../api/keys';
import { queryClient } from '../../api/queries';
import { gathered, onEvent } from '../../lib/events';

const again = gathered(() => { for (const k of [K.build, K.engine]) void queryClient.invalidateQueries({ queryKey: [k] }); }, 150);
onEvent(['build.changed', 'stream.back'], again);
// the engine stopped or answers again: what shows it (its state, the status, the cards) is read again
onEvent(['engine.back', 'engine.stopped'], () => { for (const k of [K.engine, K.status]) void queryClient.invalidateQueries({ queryKey: [k] }); });
