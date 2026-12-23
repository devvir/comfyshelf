// A selection's actions, floating over the bottom of the window: showing them moves nothing under the cursor.
import { useEffect } from 'react';
import { Button } from '../atoms';
import s from './SelectionBar.module.css';

export interface BarAction { label: string; run: () => void; danger?: boolean; title?: string }

/** A message floating above the bar, with what it offers (a whole page selected: select everything listed). */
export interface BarOffer { text: string; action?: string; run?: () => void }

/** count: how many are selected (a number, or words such as "All 8.5K"). children: a control of the selection itself
 *  (how Shift selects), shown after the actions. offer: a message above the bar. */
export function SelectionBar({ count, actions, offer, children }: { count: number | string; actions: BarAction[]; offer?: BarOffer | null; children?: React.ReactNode }) {
  useEffect(() => {  // while it shows, a phone has no room at the bottom for the live preview (LivePreview.module.css)
    document.body.dataset.selection = '';
    return () => { delete document.body.dataset.selection; };
  }, []);
  return (
    <div className={s.bar} role="toolbar" aria-label="Selection">
      {offer && <div className={s.offer} role="status">{offer.text}
        {offer.action && <Button size="compact-xs" tone="primary" onClick={offer.run}>{offer.action}</Button>}</div>}
      <b>{count} selected</b>
      {actions.map(a => <Button key={a.label} size="compact-sm" tone={a.danger ? 'danger' : 'default'}
        title={a.title} onClick={a.run}>{a.label}</Button>)}
      {children}
    </div>
  );
}
