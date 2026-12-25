// What a New task request would do: how many jobs are new, which exist or are queued already (task/planned.ts).
import { client, ok } from '../../api/client';
import type { paths } from '../../api/schema';
import { usePlanned } from '../task/planned';

type Body = paths['/api/gen/plan']['post']['requestBody']['content']['application/json'];

export const usePlan = (body: Body | null | undefined | false, blocked: boolean) =>
  usePlanned(body, blocked, (b, signal) => ok(client.POST('/api/gen/plan', { body: b, signal })));
