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
  if (owner) switchTo(k, stored(base, owner));
  return store;
}

/** The page is now for this user: every kept store holds theirs. */
export function keepFor(o: Owner): void {
  owner = o;
  for (const [base, k] of stores) switchTo(k, stored(base, o));
}
