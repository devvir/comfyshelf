import type { WindowDef } from '../../app/windows';
import { closeTexts } from './open';
import { TextsWindow } from './TextsWindow';

export const window: WindowDef = { name: 'Instructions', View: TextsWindow, order: 90, close: closeTexts };
