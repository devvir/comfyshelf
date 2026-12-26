// Files asked for whose jobs are still being added to the queue (app/orders): said in the Queue's bar, with a way to stop.
import { useState } from 'react';
import { client, ok } from '../../api/client';
import { refresh, useStatus } from '../../api/queries';
import { count, plural } from '../../lib/format';
import { Button, toast, toastError } from '../../ui';

export function Adding() {
  const { data: st } = useStatus(), [busy, setBusy] = useState(false);
  if (!st?.adding) return null;
  const stop = async () => {
    setBusy(true);
    try {
      const r = await ok(client.POST('/api/queue/adding/stop'));
      toast(`Stopped. ${plural(r.stopped, 'file')} will not be added. The jobs already added stay in the queue.`);
      await refresh.queue();
    } catch (e) { toastError(e); }
    setBusy(false);
  };
  return <span data-adding> · adding {count(st.adding)} more <Button size="compact-xs" loading={busy} onClick={() => void stop()}>Stop adding</Button></span>;
}
