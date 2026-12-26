import { onEvent } from '../../lib/events';
import { again } from './store';

onEvent('film.changed', e => again(e.data.id as number));
onEvent('stream.back', () => again());
