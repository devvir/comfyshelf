// Who the page is for. Everything the page keeps belongs to one user in one space: what it fetched, what is
// selected or open, the live stream, and what the browser remembers (the filters, the sizes, the open workflows).
// When the user or the space changes (sign-in, sign-out, a space switch), all of it is let go and read again for
// the new one, so nothing of one user is shown to, or saved for, another on the same browser.
import { queryClient } from '../../api/queries';
import { answersFor } from '../../app/offline';
import { reconnect } from '../../lib/events';
import { useSession } from '../../store/session';
import { useUi } from '../../store/ui';
import { keepFor } from '../../store/kept';
import { draftsFor } from '../task/drafts';

interface Identity { user: number | null; root: boolean; space: number | null }
let now: Identity | null = null;
const blank = useSession.getState();  // the session as a fresh page has it

/** Called with whoever the server says the page is for (AccessGate), each time it answers. at: when, by the server's clock. */
export function identity(next: Identity, at: number): void {
  const was = now;
  now = next;
  if (was && was.user === next.user && was.space === next.space) return;
  keepFor(next);
  answersFor(next.user === null ? null : `${next.user}.${next.space}`);  // (what the page reads without a connection is this one's alone)
  if (was) {  // someone else, or somewhere else: nothing of before stays
    useSession.setState({ ...blank, picked: new Set(), stale: new Set() });
    if (was.user === next.user) useUi.getState().set({ f: {}, q: '', focus: { gallery: '', compare: null } });  // another space: its own collections, tags and prompts
    void queryClient.resetQueries({ predicate: q => q.queryKey[0] !== 'access' });
  }
  if (next.user !== null) draftsFor(`${next.user}.${next.space}`);  // the task windows left open in this browser tab
  if (next.user !== null) reconnect(at);  // the stream is of one user in one space: opened for this one
}
