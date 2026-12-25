import type { WindowDef } from '../../app/windows';
import { useSession } from '../../store/session';
import { ShortcutsWindow } from './ShortcutsWindow';

export const window: WindowDef = { name: 'Shortcuts', order: 46, View: ShortcutsWindow, close: () => useSession.getState().set({ shortcuts: false }) };
