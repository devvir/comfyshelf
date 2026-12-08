// What jobs and prompts have in common (the Attributes window, the side panel's rows for a job) read again when
// images or jobs change.
import { queryClient } from '../../api/queries';
import { gathered, onEvent } from '../../lib/events';

const again = gathered(() => void queryClient.invalidateQueries({ queryKey: ['shared-attrs'] }));
onEvent(['image.changed', 'job.queued', 'job.ended', 'stream.back'], again);
