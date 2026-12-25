// The downloads in the status bar, while there are any (DownloadsButton says when).
import type { StatusDef } from '../../app/status';
import { DownloadsButton } from './DownloadsButton';

export const status: StatusDef[] = [{ id: 'downloads', order: 30, side: 'start', View: DownloadsButton }];
