import { lazy, Suspense } from 'react';
import type { TabDef } from '../../app/tabs';

// the pages come with their own part of the bundle, fetched the first time Help opens
const HelpView = lazy(() => import('./HelpView'));
const Help = () => <Suspense fallback={null}><HelpView /></Suspense>;

export const tab: TabDef = { id: 'help', label: 'Documentation', icon: 'help', order: 90, View: Help, place: 'doc', opens: 'menu' };
