import type { WindowDef } from '../../app/windows';
import { useSession } from '../../store/session';
import { Enhance } from './Enhance';

export const window: WindowDef = { name: 'Enhance', order: 20, View: Enhance, close: () => useSession.getState().set({ enhance: null }) };
