import type { ImageAction } from '../../app/imageMenu';
import { scenesEntry } from './store';

export const imageMenu: ImageAction[] = [{ id: 'scenes', label: 'Edit the scenes of its film', order: 30, entry: (it, picked) => picked.length > 1 && picked.includes(it) ? null : scenesEntry(it) }];
