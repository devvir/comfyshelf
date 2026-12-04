// The page: the top bar, the current tab, the side panel, the live preview, and the windows.
import { useUi } from './store/ui';
import { Header } from './features/shell/Header';
import { LogDrawer } from './features/shell/LogDrawer';
import { ConfirmHost, ContextMenuHost, ErrorBoundary } from './ui';
import { GalleryPage } from './features/gallery/GalleryPage';
import { QueueView } from './features/queue/QueueView';
import { ModelsView } from './features/models/ModelsView';
import { WorkflowsView } from './features/workflows/WorkflowsView';
import { PromptsView } from './features/prompts/PromptsView';
import { CanvasView } from './features/canvas/CanvasView';
import { ManagerView } from './features/manager/ManagerView';
import { DetailPanel } from './features/detail/DetailPanel';
import { LivePreview } from './features/preview/LivePreview';
import { NewTask } from './features/gen/NewTask';
import { Enhance } from './features/enhance/Enhance';
import { Settings } from './features/settings/Settings';
import { AliasDialog } from './features/names/AliasDialog';
import { ListModal } from './features/gallery/ListModal';
import './features/shell/keys';
import s from './App.module.css';

export function App() {
  const tab = useUi(u => u.tab);
  return (
    <div className={s.app}>
      <Header />
      <main className={s.main}>
        <ErrorBoundary key={tab} name="This tab">
          {tab === 'gallery' ? <GalleryPage /> : tab === 'canvas' ? <CanvasView /> : tab === 'queue' ? <QueueView /> : tab === 'models' ? <ModelsView />
            : tab === 'workflows' ? <WorkflowsView /> : tab === 'manager' ? <ManagerView /> : <PromptsView />}
        </ErrorBoundary>
      </main>
      <ErrorBoundary name="The side panel"><DetailPanel /></ErrorBoundary>
      <ErrorBoundary name="The live preview"><LivePreview /></ErrorBoundary>
      <LogDrawer />
      <ErrorBoundary name="New task"><NewTask /></ErrorBoundary>
      <ErrorBoundary name="Enhance"><Enhance /></ErrorBoundary>
      <ErrorBoundary name="Settings"><Settings /></ErrorBoundary>
      <AliasDialog />
      <ListModal />
      <ContextMenuHost />
      <ConfirmHost />
    </div>
  );
}
