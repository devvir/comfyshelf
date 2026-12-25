// The engine's build, followed by the server (it is another process): its state and the engine's read again when it
// moves on or ends, on every page that shows them.
import { K } from '../../api/keys';
import { queryClient } from '../../api/queries';
import { gathered, onEvent } from '../../lib/events';

const again = gathered(() => { for (const k of [K.build, K.engine]) void queryClient.invalidateQueries({ queryKey: [k] }); }, 150);
onEvent(['build.changed', 'stream.back'], again);
// the engine stopped: what shows it (its state, the status) is read again. It answers again: everything is, since what
// a window read while it was away (its nodes, its hardware, a template's needs) says it does not answer
onEvent('engine.stopped', () => { for (const k of [K.engine, K.status]) void queryClient.invalidateQueries({ queryKey: [k] }); });
onEvent(['engine.back', 'engine.nodes'], gathered(() => void queryClient.invalidateQueries(), 500));  // engine.nodes: its nodes as they are now, read a moment after it came back
