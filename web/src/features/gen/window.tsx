import type { WindowDef } from '../../app/windows';
import { useSession } from '../../store/session';
import { NewTask } from './NewTask';

export const window: WindowDef = { name: 'New task', order: 10, View: NewTask, close: () => useSession.getState().set({ gen: null }) };
