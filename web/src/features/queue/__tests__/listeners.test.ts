import { describe, expect, it } from 'vitest';
import { K } from '../../../api/keys';
import { queryClient } from '../../../api/queries';
import type { ComfyStatus } from '../../../api/types';
import { dispatch } from '../../../lib/events';
import '../listeners';

const ev = (name: string, id: string) => ({ name, profile: 0, data: { id }, at: 0, mine: false });
const status = () => queryClient.getQueryData<ComfyStatus>([K.status])!;

describe('the queue\'s listeners', () => {
  it('keep which jobs run true between reads: a job that starts or ends is in the status at once', () => {
    queryClient.setQueryData<ComfyStatus>([K.status], { running_id: 'a', running_ids: ['a', 'b'] } as ComfyStatus);
    dispatch(ev('job.ended', 'a'));
    expect([status().running_id, status().running_ids]).toEqual(['b', ['b']]);
    dispatch(ev('job.started', 'c'));
    expect(status().running_ids).toEqual(['b', 'c']);
    dispatch(ev('job.started', 'c'));  // said twice: still once
    expect(status().running_ids).toEqual(['b', 'c']);
    dispatch(ev('job.ended', 'b')); dispatch(ev('job.ended', 'c'));
    expect([status().running_id, status().running_ids]).toEqual([null, []]);
  });
});
