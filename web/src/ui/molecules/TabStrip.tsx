// A row of document tabs (open workflows, say): one active, each closable, a + at the end. A dot marks one with
// unsaved changes. Every action is a control; middle-click closes too, and a right click opens the tab's menu (onMenu).
// Tab reaches the active one; the arrows, Home and End move to the others. Delete stays the canvas's (it deletes
// the selected nodes), so a tab is closed with its own button.
import s from './TabStrip.module.css';

export interface StripTab { id: number; label: string; dirty?: boolean }

/** name: what the tabs are, for a screen reader ("Open workflows"). add: the + button's words ("New workflow").
 *  fresh: a tab just made, shown arriving for a moment: a new tab can look exactly like the one it was made from, so
 *  the tab itself says that something happened. closable: false leaves the tabs without their × (the last one left). */
export function TabStrip({ tabs, active, onPick, onClose, onNew, onMenu, name = 'Open workflows', add = 'New workflow', fresh, closable = true }: {
  tabs: StripTab[]; active: number; onPick: (id: number) => void; onClose: (id: number) => void; onNew: () => void;
  onMenu?: (id: number, x: number, y: number) => void; name?: string; add?: string; fresh?: number | null; closable?: boolean }) {
  const onKey = (e: React.KeyboardEvent, k: number) => {
    if (e.target !== e.currentTarget) return;  // the close button's keys are its own
    const to = e.key === 'ArrowRight' ? k + 1 : e.key === 'ArrowLeft' ? k - 1 : e.key === 'Home' ? 0 : e.key === 'End' ? tabs.length - 1 : -1;
    if (to < 0 || to >= tabs.length || to === k) return;
    e.preventDefault(); e.stopPropagation();
    onPick(tabs[to].id);
    (e.currentTarget.parentElement?.querySelectorAll<HTMLElement>('[role=tab]')[to])?.focus();
  };
  return <div className={s.strip} role="tablist" aria-label={name}>
    {tabs.map((t, k) => <div key={t.id} role="tab" aria-selected={t.id === active} tabIndex={t.id === active ? 0 : -1} onKeyDown={e => onKey(e, k)} className={s.tab} data-on={t.id === active || undefined}
      data-fresh={t.id === fresh || undefined} ref={t.id === fresh ? el => el?.scrollIntoView({ block: 'nearest', inline: 'nearest' }) : undefined}
      onClick={() => onPick(t.id)} onAuxClick={e => { if (e.button === 1 && closable) onClose(t.id); }}
      onContextMenu={onMenu ? e => { e.preventDefault(); onMenu(t.id, e.clientX, e.clientY); } : undefined}>
      <span className={s.label} title={t.label}>{t.label}</span>
      {t.dirty && <span className={s.dot} title="Unsaved changes">•</span>}
      {closable && <button type="button" className={s.close} aria-label={`Close ${t.label}`} onClick={e => { e.stopPropagation(); onClose(t.id); }}>×</button>}
    </div>)}
    <button type="button" className={s.add} aria-label={add} title={add} onClick={onNew}>+</button>
  </div>;
}
