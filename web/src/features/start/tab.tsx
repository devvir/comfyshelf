import type { TabDef } from '../../app/tabs';
import { StartView } from './StartView';

export const tab: TabDef = { id: 'start', label: 'Start', icon: 'home', order: 0, View: StartView };
