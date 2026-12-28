// A selection's actions, floating over the bottom of the window: showing them moves nothing under the cursor.
import { useEffect, useRef } from 'react';
import { Button } from '../atoms';
import s from './SelectionBar.module.css';

export interface BarAction { label: string; run: () => void; danger?: boolean; title?: string }

/** A message floating above the bar, with what it offers (a whole page selected: select everything listed). */
export interface BarOffer { text: string; action?: string; run?: () => void }

/** count: how many are selected (a number, or words such as "All 8.5K"). actions: the few that matter most. more: opens
 *  the menu of the selection, with everything else, at the place given (the bar's More... button). children: a control
 *  of the selection itself (how Shift selects), shown after the actions. offer: a message above the bar. */
export function SelectionBar({ count, actions, more, offer, children }: { count: number | string; actions: BarAction[]; more?: (x: number, y: number) => void;
  offer?: BarOffer | null; children?: React.ReactNode }) {
  const bar = useRef<HTMLDivElement>(null);
  useEffect(() => {  // while it shows, a phone's page ends where it begins (App.module.css): its height is said
    const { style, dataset } = document.body;
    dataset.selection = '';
    const ro = new ResizeObserver(() => style.setProperty('--cs-selection', `${bar.current?.offsetHeight ?? 0}px`));
    ro.observe(bar.current!);
    return () => { ro.disconnect(); delete dataset.selection; style.removeProperty('--cs-selection'); };
  }, []);
  return (
    <div ref={bar} className={s.bar} role="toolbar" aria-label="Selection">
      {offer && <div className={s.offer} role="status">{offer.text}
        {offer.action && <Button size="compact-xs" tone="primary" onClick={offer.run}>{offer.action}</Button>}</div>}
      <b>{count} selected</b>
      {actions.map(a => <Button key={a.label} size="compact-sm" tone={a.danger ? 'danger' : 'default'}
        title={a.title} onClick={a.run}>{a.label}</Button>)}
      {more && <Button size="compact-sm" aria-haspopup="menu" title="Everything else that can be done with the selection"
        onClick={e => { const r = e.currentTarget.getBoundingClientRect(); more(r.left, r.top); }}>More...</Button>}
      {children}
    </div>
  );
}
