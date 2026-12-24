import { lazy, Suspense } from 'react';
import type { TabDef } from '../../app/tabs';

// the editor's page and its player come with their own part of the bundle, fetched the first time the tab opens
const EditorPage = lazy(() => import('./EditorPage'));
const Editor = () => <Suspense fallback={null}><EditorPage /></Suspense>;

export const tab: TabDef = { id: 'editor', label: 'Editor', icon: 'video', order: 25, View: Editor, place: 'edit' };
