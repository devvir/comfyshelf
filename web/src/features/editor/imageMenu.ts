import type { ImageAction } from '../../app/imageMenu';
import { editEntry } from './menu';

export const imageMenu: ImageAction[] = [{ id: 'edit', label: 'Edit in the video editor', keys: ['Alt+E'], order: 40, entry: editEntry }];
