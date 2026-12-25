// The gallery's tabs, above it: one open, each closable while there is more than one, a + to make another (tabs.ts).
import { TabStrip, askText, moveEntries, showMenu } from '../../ui';
import { closeOthers, closeTab, newTab, openTab, orderTabs, renameTab, tabLabel, useGalleryTabs, useOpenTab, useTabs } from './tabs';

async function rename(id: number, now: string) {
  const name = await askText({ title: 'Rename tab', action: 'Rename', input: { label: 'Name', value: now } });
  if (name != null) renameTab(id, name);
}

export function Tabs() {
  const tabs = useTabs(), open = useOpenTab(), fresh = useGalleryTabs(s => s.fresh), many = tabs.length > 1;
  const menu = (id: number, x: number, y: number) => {
    const t = tabs.find(v => v.id === id);
    if (!t) return;
    showMenu(x, y, [
      { label: 'Rename...', run: () => void rename(id, t.name || tabLabel(t)) },
      ...(t.name ? [{ label: 'Name by what it shows', run: () => renameTab(id, '') }] : []),
      ...moveEntries(tabs.map(v => v.id), id, orderTabs),
      { label: 'New tab', title: 'Alt+N', run: newTab },
      ...(many ? ['-' as const, { label: 'Close', run: () => closeTab(id) }, { label: 'Close the other tabs', run: () => closeOthers(id) }] : []),
    ]);
  };
  return <div data-gallery-tabs>
    <TabStrip name="Gallery tabs" add="New tab (Alt+N)" tabs={tabs.map(t => ({ id: t.id, label: tabLabel(t) }))} active={open} fresh={fresh} closable={many}
      onPick={openTab} onClose={closeTab} onNew={newTab} onMenu={menu} onOrder={orderTabs}
      onRename={id => { const t = tabs.find(v => v.id === id); if (t) void rename(id, t.name || tabLabel(t)); }} />
  </div>;
}
