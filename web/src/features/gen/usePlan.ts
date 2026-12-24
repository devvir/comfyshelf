// What a request would do, worked out as it changes (a moment after the last change): how many jobs are new, which
// exist or are queued already. Nothing is sent.
import { useEffect, useState } from 'react';
import { client, errorText, ok } from '../../api/client';
import type { GenPlan } from '../../api/types';
import type { paths } from '../../api/schema';
import { useDebouncedValue } from '../../ui';

type Body = paths['/api/gen/plan']['post']['requestBody']['content']['application/json'];

/** body: the request (null: nothing to ask yet); blocked: the workflow cannot run as it is. again(): asks once more. */
export function usePlan(body: Body | null | undefined | false, blocked: boolean) {
  const [debounced] = useDebouncedValue(body, 300);
  const [plan, setPlan] = useState<GenPlan | null>(null), [planError, setPlanError] = useState<string | null>(null), [nonce, setNonce] = useState(0);
  useEffect(() => {
    if (!debounced || blocked) { setPlan(null); setPlanError(null); return; }  // an earlier answer's error is not this form's
    const ctl = new AbortController();
    setPlanError(null);
    ok(client.POST('/api/gen/plan', { body: debounced, signal: ctl.signal })).then(setPlan).catch(e => { if (e.name !== 'AbortError') { setPlan(null); setPlanError(errorText(e)); } });
    return () => ctl.abort();
  }, [debounced, blocked, nonce]);
  const checking = body !== debounced || (!!body && !plan && !planError && !blocked);
  return { plan, planError, checking, setPlanError, again: () => { setPlan(null); setNonce(n => n + 1); } };
}
