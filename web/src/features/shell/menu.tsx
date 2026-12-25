// The shelf's own entries in the menu: scan the file system for what changed outside ComfyShelf, and sign out.
import { client, ok } from '../../api/client';
import { queryClient } from '../../api/queries';
import type { MenuDef } from '../../app/menu';
import { runJob } from './jobs';

export const menu: MenuDef[] = [
  { id: 'scan', label: 'Scan file system', section: 20, order: 10, who: 'root', run: () => void runJob('scan+move'),
    title: 'Finds files added, moved or deleted outside ComfyShelf' },
  { id: 'sign-out', label: 'Log out', section: 40, order: 10, who: 'signed-in',
    run: async () => { await ok(client.POST('/api/access/sign-out')); await queryClient.invalidateQueries(); } },
];
