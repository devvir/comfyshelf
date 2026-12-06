import type { TabDef } from '../../app/tabs';
import { ExploreView } from './ExploreView';

export const tab: TabDef = { id: 'explore', label: 'Explore', icon: 'explore', order: 35, View: ExploreView };
