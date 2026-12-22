import type { WindowDef } from '../../app/windows';
import { FailedWindow } from './FailedWindow';

export const window: WindowDef = { name: 'Failed jobs', order: 23, View: FailedWindow };
