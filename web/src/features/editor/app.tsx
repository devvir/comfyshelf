import { lazy, Suspense } from 'react';
import type { AppDef, AppProps } from '../../app/work';

// the editor's page and its player come with their own part of the bundle, fetched the first time one opens
const EditorPage = lazy(() => import('./EditorPage'));
const Editor = (p: AppProps) => <Suspense fallback={null}><EditorPage {...p} /></Suspense>;

export const apps: AppDef[] = [{ id: 'editor', label: 'Video editor', icon: 'video', order: 10, View: Editor }];
