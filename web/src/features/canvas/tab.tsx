import type { TabDef } from '../../app/tabs';
import { CanvasView } from './CanvasView';

export const tab: TabDef = { id: 'canvas', label: 'Canvas', icon: 'canvas', order: 10, View: CanvasView };
