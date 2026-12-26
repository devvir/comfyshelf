// The page: the top bar, the current tab, the side panel, the status bar and its logs, the live preview, and the windows.
import { useUi } from './store/ui';
import { TABS, tabOf } from './app/tabs';
import { apps, renameWork, settle, turnWork, watchWork, workOf } from './app/work';
import { useExtensions } from './extension/run';
import { tools } from './app/tools';
import { windows } from './app/windows';
import { goTool } from './app/nav';
import { useEffect } from 'react';
import { longPressIsRightClick } from './lib/press';
import { Header } from './features/shell/Header';
import { TabBar } from './features/shell/TabBar';
import { LogDock } from './features/shell/LogDock';
import { StatusBar } from './features/shell/StatusBar';
import { ConfirmHost, ContextMenuHost, ErrorBoundary, HeldBar, usePhone } from './ui';
import { DetailPanel } from './features/detail/DetailPanel';
import { LivePreview } from './features/preview/LivePreview';
import './app/listeners';  // the server's events, and what reacts to them
import './app/keys';
import './features/shell/stay';  // keys and the mouse stay in ComfyShelf
import s from './App.module.css';

export function App() {
  const id = useUi(u => u.tab), known = tools.use(), over = windows.use();
  useEffect(watchWork, []);
  useEffect(longPressIsRightClick, []);  // a finger held still: the menu a right click shows
  useEffect(() => { if (!TABS.some(t => t.id === id) && known.some(t => t.id === id)) goTool(id); }, [id, known]);  // a tab that became a tool
  apps.use();  // an extension's arrives a moment after the page
  const extended = !!useExtensions(), work = workOf(id), tab = tabOf(id), phone = usePhone();
  useEffect(() => { if (work) settle(); }, [id, !!work]);  // eslint-disable-line react-hooks/exhaustive-deps -- once its app is there
  return (
    <div className={s.app} data-phone={phone || undefined}>
      <Header />
      <main className={s.main}>
        {work ? <ErrorBoundary key={id} name="This tab"><work.app.View item={work.item} turn={(item, title) => turnWork(id, item, title)} rename={title => renameWork(id, title)} /></ErrorBoundary>
          : tab.id === id || extended ? <ErrorBoundary key={tab.id} name="This tab"><tab.View /></ErrorBoundary> : null}
        <ErrorBoundary name="The side panel"><DetailPanel /></ErrorBoundary>
        <ErrorBoundary name="The logs"><LogDock /></ErrorBoundary>
      </main>
      {phone ? <div className={s.foot}><HeldBar /><ErrorBoundary name="The status bar"><StatusBar /></ErrorBoundary><TabBar /></div>
        : <ErrorBoundary name="The status bar"><StatusBar /></ErrorBoundary>}
      <ErrorBoundary name="The live preview"><LivePreview /></ErrorBoundary>
      {over.map(w => <ErrorBoundary key={`${w.order}/${w.name}`} name={w.name} window onClose={w.close}><w.View /></ErrorBoundary>)}
      {!phone && <HeldBar />}
      <ContextMenuHost />
      <ConfirmHost />
    </div>
  );
}
