import type { WindowDef } from '../../app/windows';
import { Picker } from './Picker';
import { usePicking } from './picking';

export const window: WindowDef = { name: 'Gallery picker', order: 90, View: Picker, close: () => usePicking.getState().request?.done([]) };
