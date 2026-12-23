import type { WindowDef } from '../../app/windows';
import { Apply } from './Apply';
import { useApply } from './applying';

export const window: WindowDef = { name: 'Apply', order: 21, View: Apply, close: () => useApply.setState({ req: null }) };
