// Who is using the page, as the access answer says it (api/queries: the 'access' query). One place asks.
import { queryClient } from '../api/queries';

/** Root, or a ComfyShelf without sign-in (everyone is root there). */
export const isRoot = () => { const a = queryClient.getQueryData<{ user?: { role?: string } | null }>(['access']); return !a?.user || a.user.role === 'root'; };
