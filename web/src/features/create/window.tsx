import type { WindowDef } from '../../app/windows';
import { useSession } from '../../store/session';
import { CreateWindow } from './CreateWindow';

export const window: WindowDef = { name: 'New task', order: 9, View: CreateWindow, close: () => useSession.getState().set({ creating: false }) };
