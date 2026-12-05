import type { TabDef } from '../../app/tabs';
import { CanvasView } from './CanvasView';

export const tab: TabDef = { id: 'canvas', label: 'Canvas', order: 10, View: CanvasView };
