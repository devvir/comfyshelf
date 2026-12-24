import { lazy, Suspense } from 'react';
import type { TabDef } from '../../app/tabs';

// the editor's page and its player come with their own part of the bundle, fetched the first time the tab opens
const EditorPage = lazy(() => import('./EditorPage'));
const Editor = () => <Suspense fallback={null}><EditorPage /></Suspense>;

// opened from a video (its menu) or the icon among the bar's tools: not a tab of its own, for a view used now and then
export const tab: TabDef = { id: 'editor', label: 'Video editor', icon: 'video', order: 25, View: Editor, place: 'edit', opens: 'tools' };
