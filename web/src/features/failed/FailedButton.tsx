// How many failed jobs are kept, in the Queue tab: opens their list. Not there when none failed.
import { Button } from '../../ui';
import { openFailed, useFailedCount } from './api';

export function FailedButton() {
  const n = useFailedCount().data?.n ?? 0;
  return n ? <Button size="compact-sm" tone="danger" title="Failed jobs, kept" onClick={openFailed}>{n} failed</Button> : null;
}
