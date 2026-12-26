// By how it looks: any image that has a picture, whatever is known of how it was made.
import type { ImageAction } from '../../app/imageMenu';
import { similarEntries } from './similar';

export const imageMenu: ImageAction[] = [{ id: 'similar', label: 'Similar...', order: 60, looks: true, entry: it => it.making ? null : similarEntries(it.id) }];
