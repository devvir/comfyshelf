// Who is using the page, as the access answer says it. One place asks: every view reads this query.
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../api/client';
import { queryClient } from '../api/queries';
import { keepAccess, keptAccess } from './offline';

const fresh = () => ok(client.GET('/api/access'));
type Fresh = Awaited<ReturnType<typeof fresh>>;

/** Who this is, as the server says. When it cannot be asked (no connection) and it answered on this device before,
 *  its last word, marked away: the page opens on what it has, and says the server is not reachable (AccessGate). */
async function asked(): Promise<Fresh & { away?: true }> {
  try { return keepAccess(await fresh()); } catch (e) {
    const was = keptAccess<Fresh>();
    if (!was) throw e;
    return { ...was, away: true };
  }
}
export const accessQuery = { queryKey: ['access'], queryFn: asked, staleTime: 60_000 };
export const useAccess = () => useQuery(accessQuery);

export type Access = Awaited<ReturnType<typeof accessQuery.queryFn>>;
export const accessNow = () => queryClient.getQueryData<Access>(['access']);
const rootOf = (a: Access | undefined) => !a?.user || a.user.role === 'root';

/** Root, or a ComfyShelf without sign-in (everyone is root there). */
export const isRoot = () => rootOf(queryClient.getQueryData<Access>(['access']));
/** The same, for a view: drawn again when it changes. */
export const useRoot = () => useQuery({ ...accessQuery, select: rootOf }).data ?? false;
