import type { WindowDef } from '../../app/windows';
import { Apply, closeApply } from './Apply';

export const window: WindowDef = { name: 'Apply', order: 21, View: Apply, close: closeApply };
