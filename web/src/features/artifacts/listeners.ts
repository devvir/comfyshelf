// Artifacts kept for a job (artifact.kept): the side panel's Artifacts group and the image's count read again.
import { K } from '../../api/keys';
import { queryClient } from '../../api/queries';
import { gathered, onEvent } from '../../lib/events';
import { ARTIFACTS } from './artifacts';

onEvent(['artifact.kept', 'image.gone'], gathered(() => {
  void queryClient.invalidateQueries({ queryKey: [ARTIFACTS] });
  void queryClient.invalidateQueries({ queryKey: [K.image] });
}, 200));
