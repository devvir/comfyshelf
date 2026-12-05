// The page: the top bar, the current tab, the side panel, the live preview, and the windows.
import { useUi } from './store/ui';
import { TABS, tabOf } from './app/tabs';
import { TOOLS } from './app/tools';
import { goTool } from './app/nav';
import { useEffect } from 'react';
import { Header } from './features/shell/Header';
import { LogDrawer } from './features/shell/LogDrawer';
import { ConfirmHost, ContextMenuHost, ErrorBoundary } from './ui';
import { DetailPanel } from './features/detail/DetailPanel';
import { LivePreview } from './features/preview/LivePreview';
import { NewTask } from './features/gen/NewTask';
import { Enhance } from './features/enhance/Enhance';
import { CompareWindow } from './features/compare/CompareWindow';
import { ImportOffer } from './features/manager/ImportOffer';
import { LabelsDialog } from './features/labels/LabelsDialog';
import { Settings } from './features/settings/Settings';
import { AliasDialog } from './features/names/AliasDialog';
import { ListModal } from './features/gallery/ListModal';
import './features/shell/keys';
import s from './App.module.css';

export function App() {
  const id = useUi(u => u.tab);
  useEffect(() => { if (!TABS.some(t => t.id === id) && TOOLS.some(t => t.id === id)) goTool(id); }, [id]);  // a tab that became a tool
  const tab = tabOf(id);
  return (
    <div className={s.app}>
      <Header />
      <main className={s.main}>
        <ErrorBoundary key={tab.id} name="This tab"><tab.View /></ErrorBoundary>
      </main>
      <ErrorBoundary name="The side panel"><DetailPanel /></ErrorBoundary>
      <ErrorBoundary name="The live preview"><LivePreview /></ErrorBoundary>
      <LogDrawer />
      <ErrorBoundary name="New task"><NewTask /></ErrorBoundary>
      <ErrorBoundary name="Enhance"><Enhance /></ErrorBoundary>
      <ErrorBoundary name="Compare"><CompareWindow /></ErrorBoundary>
      <ErrorBoundary name="Import"><ImportOffer /></ErrorBoundary>
      <ErrorBoundary name="Collection & tags"><LabelsDialog /></ErrorBoundary>
      <ErrorBoundary name="Settings"><Settings /></ErrorBoundary>
      <AliasDialog />
      <ListModal />
      <ContextMenuHost />
      <ConfirmHost />
    </div>
  );
}
