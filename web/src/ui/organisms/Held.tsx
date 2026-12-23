// Windows put aside: a window inside a HoldScope can be put aside with its header's button and comes back from a
// pill at the bottom of the page, as it was (its fields, a prompt being written for it). Every window inside the
// scope goes with it (a window opened from it, such as the prompt helper's). A window inside the scope says what it
// is doing (useHeldStatus), shown on its pill: "Writing the prompt…", then "Prompt ready".
import { createContext, useContext, useEffect, useMemo, useState } from 'react';
import { Loader, UnstyledButton } from '@mantine/core';
import { create } from 'zustand';
import { IconButton } from '../atoms';
import { usePhone } from '../phone';
import s from './Held.module.css';

export interface HeldWindow { id: string; title: string; status?: string; ready?: boolean; open: () => void; close: () => void }
const useHeld = create<{ list: HeldWindow[] }>(() => ({ list: [] }));
const put = (w: HeldWindow) => useHeld.setState(h => ({ list: [...h.list.filter(x => x.id !== w.id), w] }));
const drop = (id: string) => useHeld.setState(h => ({ list: h.list.filter(x => x.id !== id) }));

interface Scope { held: boolean; hold?: () => void; status: (text: string | null, ready?: boolean) => void }
export const HeldContext = createContext<Scope>({ held: false, status: () => {} });

/** The windows of one task, which can be put aside together. held: they are aside now (the owner keeps them
 *  mounted, hidden); hold: put them aside; open: bring them back; close: close them (asking first if changes would
 *  be lost). title: what the pill says. */
export function HoldScope({ id, title, held, hold, open, close, children }: { id: string; title: string; held: boolean;
  hold: () => void; open: () => void; close: () => void; children: React.ReactNode }) {
  const [said, setSaid] = useState<{ text: string | null; ready: boolean }>({ text: null, ready: false });
  useEffect(() => {
    if (!held) return drop(id);
    put({ id, title, status: said.text ?? undefined, ready: said.ready, open, close });
  }, [id, title, held, said, open, close]);
  useEffect(() => () => drop(id), [id]);
  const value = useMemo<Scope>(() => ({ held, hold, status: (text, ready = false) => setSaid(x => x.text === text && x.ready === ready ? x : { text, ready }) }), [held, hold]);
  return <HeldContext.Provider value={value}>{children}</HeldContext.Provider>;
}

/** What the window this is in is doing, for its pill while it is aside (null: nothing worth saying). */
export function useHeldStatus(text: string | null, ready = false): void {
  const { status } = useContext(HeldContext);
  useEffect(() => { status(text, ready); }, [status, text, ready]);
  useEffect(() => () => status(null), [status]);
}

/** The pills of the windows put aside, at the bottom left of the page. */
export function HeldBar() {
  const list = useHeld(h => h.list), phone = usePhone();
  if (!list.length) return null;
  return <div className={s.bar} role="region" aria-label="Put aside" data-phone={phone || undefined}>
    {list.map(w => <div key={w.id} className={s.pill} data-ready={w.ready || undefined}>
      <UnstyledButton className={s.open} onClick={w.open} title="Open again">
        {w.status && !w.ready && <Loader size={12} />}
        <span className={s.title}>{w.title}</span>
        {w.status && <span className={s.status}>{w.status}</span>}
      </UnstyledButton>
      <IconButton icon="close" label={`Close ${w.title}`} size={20} iconSize={14} onClick={w.close} />
    </div>)}
  </div>;
}
