// The queue read again when jobs are added, start or end, in this page or anywhere else.
import { refresh } from '../../api/queries';
import { gathered, onEvent } from '../../lib/events';

const again = gathered(() => void refresh.queue(), 150);
onEvent(['job.queued', 'job.started', 'job.ended', 'queue.empty', 'stream.back'], again);
