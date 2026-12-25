// The task windows open (New task, Enhance, a template's): the one shown, and those put aside, each a window of its
// own that comes back from its pill as it was left (ui's Held). A request to open one is taken in as a new window;
// it replaces the one shown, if any, and the ones put aside stay.
import { createContext, useCallback, useContext, useEffect, useRef } from 'react';
import { create } from 'zustand';
import { HoldScope } from '../../ui';
import { draftsChanged, keepWindows, type KeptWindow } from './drafts';

interface One<R> { id: string; req: R }
let made = 0;
const drafts = new Map<string, unknown>();  // by window: what was changed in it (useDraft)
const WindowId = createContext('');

/** The windows of one kind. */
export function openedWindows<R>(kind: string) {
  const use = create<{ list: One<R>[]; shown: string | null }>(() => ({ list: [], shown: null }));
  const gone = (id: string) => { drafts.delete(id); use.setState(o => ({ list: o.list.filter(x => x.id !== id), shown: o.shown === id ? null : o.shown })); };
  /** A request taken in: a window of its own, shown. */
  const open = (req: R) => {
    const id = `${kind}-${++made}`;
    use.setState(o => ({ list: [...o.list.filter(x => x.id !== o.shown), { id, req }], shown: id }));
  };
  /** Closes the window shown (a failure inside it: its report's Close). */
  const closeShown = () => { const id = use.getState().shown; if (id) gone(id); };
  // kept with the browser's tab (drafts.ts): those put aside, and the one shown when something was changed in it
  use.subscribe(draftsChanged);
  keepWindows(kind, {
    read: () => use.getState().list.filter(x => x.id !== use.getState().shown || drafts.has(x.id)).map((x): KeptWindow => ({ req: x.req, draft: drafts.get(x.id) })),
    restore: list => {
      const back = list.map(x => { const id = `${kind}-${++made}`; if (x.draft !== undefined) drafts.set(id, x.draft); return { id, req: x.req as R }; });
      if (back.length) use.setState(o => ({ list: [...back, ...o.list] }));  // put aside: each opens from its pill
    },
    clear: () => { use.getState().list.forEach(x => drafts.delete(x.id)); use.setState({ list: [], shown: null }); },
  });
  return { use, gone, open, closeShown };
}

/** What was changed in the window this is in, kept with it (drafts.ts). The first is what it had when the page was read
 *  again (undefined: a new window); the second keeps what it has now (undefined: nothing worth keeping). Plain values
 *  only: it is saved as JSON. */
export function useDraft<D>(): [D | undefined, (now: D | undefined) => void] {
  const id = useContext(WindowId), had = useRef(drafts.get(id) as D | undefined);
  const save = useCallback((now: D | undefined) => { if (now === undefined) drafts.delete(id); else drafts.set(id, now); draftsChanged(); }, [id]);
  return [had.current, save];
}

/** Each window of a kind, in its scope. title: what its pill says. req: the request to open one (a store's slot), cleared once taken in.
 *  children: the window itself; done closes it at once; closer: what its X asks first, when set (changes would be lost). */
export function OpenedWindows<R>({ of, title, req, clear, children }: {
  of: ReturnType<typeof openedWindows<R>>; title: string | ((req: R) => string); req: R | null; clear: () => void;
  children: (req: R, done: () => void, closer: React.MutableRefObject<(() => void) | null>) => React.ReactNode;
}) {
  const { list, shown } = of.use();
  useEffect(() => { if (req) { of.open(req); clear(); } }, [req]);  // eslint-disable-line react-hooks/exhaustive-deps
  return <>{list.map(o => <Opened key={o.id} of={of} id={o.id} title={typeof title === 'string' ? title : title(o.req)} shown={o.id === shown}>
    {(done, closer) => children(o.req, done, closer)}
  </Opened>)}</>;
}

function Opened<R>({ of, id, title, shown, children }: { of: ReturnType<typeof openedWindows<R>>; id: string; title: string; shown: boolean;
  children: (done: () => void, closer: React.MutableRefObject<(() => void) | null>) => React.ReactNode }) {
  const closer = useRef<(() => void) | null>(null);
  const done = useCallback(() => of.gone(id), [of, id]);
  const hold = useCallback(() => of.use.setState({ shown: null }), [of]);
  const open = useCallback(() => of.use.setState({ shown: id }), [of, id]);  // the one shown before, if any, is put aside
  const close = useCallback(() => (closer.current ?? done)(), [done]);
  return <HoldScope id={id} title={title} held={!shown} hold={hold} open={open} close={close}><WindowId.Provider value={id}>{children(done, closer)}</WindowId.Provider></HoldScope>;
}
