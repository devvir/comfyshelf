// Who the page is for. Everything the page keeps belongs to one user in one space: what it fetched, what is
// selected or open, the live stream, and what the browser remembers (the filters, the sizes, the open workflows).
// When the user or the space changes (sign-in, sign-out, a space switch), all of it is let go and read again for
// the new one, so nothing of one user is shown to, or saved for, another on the same browser.
import { queryClient } from '../../api/queries';
import { reconnect } from '../../lib/events';
import { useSession } from '../../store/session';
import { useUi } from '../../store/ui';
import { useCanvas } from '../canvas/store';

interface Identity { user: number | null; root: boolean; space: number | null }
let now: Identity | null = null;
const blank = useSession.getState();  // the session as a fresh page has it

/** The browser's memory of a user: root's keeps the names it always had; another user's has its own. */
const stored = (base: string, id: Identity) => (id.root || id.user === null ? base : `${base}@${id.user}`);

interface Kept<T> {
  getInitialState: () => T;
  setState: (state: T, replace: true) => void;
  persist: { getOptions: () => { name?: string }; setOptions: (o: { name: string }) => void; rehydrate: () => unknown; clearStorage: () => void };
}

function switchTo<T>(store: Kept<T>, name: string) {
  if (store.persist.getOptions().name === name) return;
  store.persist.setOptions({ name: `${name}:blank` });
  store.setState(store.getInitialState(), true);  // nothing of the last user's stays (saved under a name of no one's, removed next)
  store.persist.clearStorage();
  store.persist.setOptions({ name });
  void store.persist.rehydrate();                 // what this user had, over the blank state
}

function remember(id: Identity) {
  switchTo(useUi as unknown as Kept<unknown>, stored('comfyshelf', id));
  switchTo(useCanvas as unknown as Kept<unknown>, stored('comfyshelf-canvas', id));
}

/** Called with whoever the server says the page is for (AccessGate), each time it answers. */
export function identity(next: Identity): void {
  const was = now;
  now = next;
  if (was && was.user === next.user && was.space === next.space) return;
  remember(next);
  if (was) {  // someone else, or somewhere else: nothing of before stays
    useSession.setState({ ...blank, picked: new Set(), stale: new Set() });
    if (was.user === next.user) useUi.getState().set({ f: {}, q: '', focus: { gallery: '', compare: null } });  // another space: its own collections, tags and prompts
    void queryClient.resetQueries({ predicate: q => q.queryKey[0] !== 'access' });
  }
  if (next.user !== null) reconnect();  // the stream is of one user in one space: opened for this one
}
