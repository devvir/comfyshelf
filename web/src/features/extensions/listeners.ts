// The extensions' containers were set up, or could not be (app/containers.py): Settings shows it.
import { queryClient } from '../../api/queries';
import { onEvent } from '../../lib/events';

onEvent(['extensions.changed'], () => void queryClient.invalidateQueries({ queryKey: ['extensions'] }));
