import type { WindowDef } from '../../app/windows';
import { NewTask } from './NewTask';

export const window: WindowDef = { name: 'New task', order: 10, View: NewTask };
