// Who is using the page, as the access answer says it. One place asks: every view reads this query.
import { useQuery } from '@tanstack/react-query';
import { client, ok } from '../api/client';
import { queryClient } from '../api/queries';

export const accessQuery = { queryKey: ['access'], queryFn: () => ok(client.GET('/api/access')), staleTime: 60_000 };
export const useAccess = () => useQuery(accessQuery);

export type Access = Awaited<ReturnType<typeof accessQuery.queryFn>>;
export const accessNow = () => queryClient.getQueryData<Access>(['access']);
const rootOf = (a: Access | undefined) => !a?.user || a.user.role === 'root';

/** Root, or a ComfyShelf without sign-in (everyone is root there). */
export const isRoot = () => rootOf(queryClient.getQueryData<Access>(['access']));
/** The same, for a view: drawn again when it changes. */
export const useRoot = () => useQuery({ ...accessQuery, select: rootOf }).data ?? false;
