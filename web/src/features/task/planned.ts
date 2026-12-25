// What a queueing window's request would do, asked as the window changes: a moment after the last change, and only the
// last one's answer counts (the one before is called off). Nothing is queued by asking.
import { useEffect, useRef, useState } from 'react';
import { errorText } from '../../api/client';
import { useDebouncedValue } from '../../ui';

/** body: the request (none: nothing to ask yet; keep it the same object while nothing changes); blocked: it cannot be
 *  queued as it is. again(): asks once more. */
export function usePlanned<B, R>(body: B | null | undefined | false, blocked: boolean, ask: (body: B, signal: AbortSignal) => Promise<R>) {
  const [debounced] = useDebouncedValue(body, 300);
  const [plan, setPlan] = useState<R | null>(null), [planError, setPlanError] = useState<string | null>(null), [nonce, setNonce] = useState(0);
  const now = useRef(ask);
  now.current = ask;
  useEffect(() => {
    if (!debounced || blocked) { setPlan(null); setPlanError(null); return; }  // an earlier answer's error is not this form's
    const ctl = new AbortController();
    setPlanError(null);
    now.current(debounced, ctl.signal).then(p => { if (!ctl.signal.aborted) setPlan(p); })
      .catch(e => { if (!ctl.signal.aborted && e.name !== 'AbortError') { setPlan(null); setPlanError(errorText(e)); } });
    return () => ctl.abort();
  }, [debounced, blocked, nonce]);
  const checking = body !== debounced || (!!body && !plan && !planError && !blocked);
  return { plan, planError, checking, setPlanError, again: () => { setPlan(null); setNonce(n => n + 1); } };
}
