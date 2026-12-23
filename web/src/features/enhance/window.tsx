import type { WindowDef } from '../../app/windows';
import { closeEnhance, Enhance } from './Enhance';

export const window: WindowDef = { name: 'Enhance', order: 20, View: Enhance, close: closeEnhance };
