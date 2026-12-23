// What the browser keeps of each user (persisted stores: the filters, the open workflows, the Explore search). Each
// such store says so where it is made (perUser); when the page changes hands (identity), every one of them lets go
// of the last user's state and reads the new user's. A store made later (a tab opened for the first time) starts
// as the user the page is for now.

/** Root (or no one signed in) keeps the names it always had; another user's are their own. */
export interface Owner { user: number | null; root: boolean }

interface Kept {
  getInitialState: () => unknown;
  setState: (state: unknown, replace: true) => void;
  persist: { getOptions: () => { name?: string }; setOptions: (o: { name: string }) => void; rehydrate: () => unknown; clearStorage: () => void };
}

const stores = new Map<string, Kept>();
let owner: Owner | null = null;
let changing = false;
const after = new Set<() => void>();
/** The kept stores are being emptied and filled with another user's just now: what follows one of them (the gallery's
 *  tabs follow the gallery's look) leaves these changes alone, and looks again once they are over (onHands). */
export const changingHands = () => changing;
/** Called each time the page has changed hands and every kept store holds the new user's. */
export const onHands = (f: () => void) => { after.add(f); };

const stored = (base: string, o: Owner) => (o.root || o.user === null ? base : `${base}@${o.user}`);

function switchTo(store: Kept, name: string) {
  if (store.persist.getOptions().name === name) return;
  store.persist.setOptions({ name: `${name}:blank` });
  store.setState(store.getInitialState(), true);  // nothing of the last user's stays (saved under a name of no one's, removed next)
  store.persist.clearStorage();
  store.persist.setOptions({ name });
  void store.persist.rehydrate();                 // what this user had, over the blank state
}

/** This persisted store is kept per user, under `base` (its persist name). */
export function perUser<S>(store: S, base: string): S {
  const k = store as unknown as Kept;
  stores.set(base, k);
  if (owner) { changing = true; try { switchTo(k, stored(base, owner)); } finally { changing = false; } }
  return store;
}

/** The page is now for this user: every kept store holds theirs. */
export function keepFor(o: Owner): void {
  owner = o;
  changing = true;
  try { for (const [base, k] of stores) switchTo(k, stored(base, o)); } finally { changing = false; }
  after.forEach(f => f());
}
