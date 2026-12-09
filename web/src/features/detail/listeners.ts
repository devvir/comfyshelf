// An image being made, in the side panel: its job read again when it starts or ends, and when an image arrives
// (its own: the panel then shows that image).
import { K } from '../../api/keys';
import { queryClient } from '../../api/queries';
import { gathered, onEvent } from '../../lib/events';

const again = gathered(() => void queryClient.invalidateQueries({ queryKey: [K.task] }), 150);
onEvent(['job.started', 'job.ended', 'image.arrived', 'stream.back'], again);
