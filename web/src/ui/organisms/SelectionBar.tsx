// A selection's actions, floating over the bottom of the window: showing them moves nothing under the cursor.
import { useEffect } from 'react';
import { Button } from '../atoms';
import s from './SelectionBar.module.css';

export interface BarAction { label: string; run: () => void; danger?: boolean; title?: string }

/** children: a control of the selection itself (how Shift selects), shown after the actions. */
export function SelectionBar({ count, actions, children }: { count: number; actions: BarAction[]; children?: React.ReactNode }) {
  useEffect(() => {  // while it shows, a phone has no room at the bottom for the live preview (LivePreview.module.css)
    document.body.dataset.selection = '';
    return () => { delete document.body.dataset.selection; };
  }, []);
  return (
    <div className={s.bar} role="toolbar" aria-label="Selection">
      <b>{count} selected</b>
      {actions.map(a => <Button key={a.label} size="compact-sm" tone={a.danger ? 'danger' : 'default'}
        title={a.title} onClick={a.run}>{a.label}</Button>)}
      {children}
    </div>
  );
}
