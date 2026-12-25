import type { WindowDef } from '../../app/windows';
import { useSession } from '../../store/session';
import { UpdateWindow } from './UpdateWindow';

export const window: WindowDef = { name: 'Update', order: 45, View: UpdateWindow, close: () => useSession.getState().set({ updates: false }) };
