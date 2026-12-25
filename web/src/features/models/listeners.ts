// What model files are, read by the server from the files themselves (models.told): the lists of models by family.
import { K } from '../../api/keys';
import { queryClient } from '../../api/queries';
import { onEvent } from '../../lib/events';

onEvent('models.told', () => { for (const k of [K.models, K.workflows, K.genTemplate]) void queryClient.invalidateQueries({ queryKey: [k] }); });
