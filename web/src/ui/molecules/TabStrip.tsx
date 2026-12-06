// A row of document tabs (open workflows, say): one active, each closable, a + at the end. A dot marks one with
// unsaved changes. Every action is a control; middle-click closes too, and a right click opens the tab's menu (onMenu).
import s from './TabStrip.module.css';

export interface StripTab { id: number; label: string; dirty?: boolean }

export function TabStrip({ tabs, active, onPick, onClose, onNew, onMenu }: {
  tabs: StripTab[]; active: number; onPick: (id: number) => void; onClose: (id: number) => void; onNew: () => void;
  onMenu?: (id: number, x: number, y: number) => void }) {
  return <div className={s.strip} role="tablist" aria-label="Open workflows">
    {tabs.map(t => <div key={t.id} role="tab" aria-selected={t.id === active} className={s.tab} data-on={t.id === active || undefined}
      onClick={() => onPick(t.id)} onAuxClick={e => { if (e.button === 1) onClose(t.id); }}
      onContextMenu={onMenu ? e => { e.preventDefault(); onMenu(t.id, e.clientX, e.clientY); } : undefined}>
      <span className={s.label} title={t.label}>{t.label}</span>
      {t.dirty && <span className={s.dot} title="Unsaved changes">•</span>}
      <button type="button" className={s.close} aria-label={`Close ${t.label}`} onClick={e => { e.stopPropagation(); onClose(t.id); }}>×</button>
    </div>)}
    <button type="button" className={s.add} aria-label="New workflow" title="New workflow" onClick={onNew}>+</button>
  </div>;
}
