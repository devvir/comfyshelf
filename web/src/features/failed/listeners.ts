// The failed jobs kept change when a job fails, and when the queue is changed from elsewhere (another window).
import { onEvent } from '../../lib/events';
import { reread } from './api';

onEvent('job.ended', e => { if ((e.data as { state?: string }).state === 'failed') reread(); });
onEvent(['queue.changed', 'stream.back'], () => reread());
