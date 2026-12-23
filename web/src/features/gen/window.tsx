import type { WindowDef } from '../../app/windows';
import { closeNewTask, NewTask } from './NewTask';

export const window: WindowDef = { name: 'New task', order: 10, View: NewTask, close: closeNewTask };
