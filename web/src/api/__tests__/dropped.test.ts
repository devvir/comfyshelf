// Only the last request asked matters: a read no view wants any more is aborted (queries.ts: reading).
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { QueryObserver } from '@tanstack/react-query';
import { client, ok } from '../client';
import { queryClient } from '../queries';

/** The requests the page made, each answered when the test says so. */
let asked: { url: string; signal: AbortSignal; answer: (body: unknown) => void }[];

beforeEach(() => {
  asked = [];
  vi.stubGlobal('fetch', (request: Request) => new Promise<Response>((done, failed) => {
    request.signal.addEventListener('abort', () => failed(request.signal.reason));
    asked.push({ url: request.url, signal: request.signal, answer: body => done(Response.json(body)) });
  }));
});
afterEach(() => { queryClient.clear(); vi.unstubAllGlobals(); });

const list = (sort: string) => ({
  queryKey: ['dropped', sort], staleTime: 0, retry: false,
  queryFn: () => ok(client.GET('/api/queue', { baseUrl: 'http://shelf.test', params: { query: { sort } } })),  // (a whole address: the test has no page)
});
const settled = () => new Promise(r => setTimeout(r, 5));  // long enough for a request asked to be on its way

describe('a read no view wants any more', () => {
  it('is aborted when the view asks for another: ten sorts in a row are one answer', async () => {
    const view = new QueryObserver(queryClient, list('seed'));
    const stop = view.subscribe(() => {});
    for (const sort of ['model', 'prompt', 'hash']) { await settled(); view.setOptions(list(sort)); }
    await settled();
    expect(asked.map(a => new URL(a.url).searchParams.get('sort'))).toEqual(['seed', 'model', 'prompt', 'hash']);
    expect(asked.map(a => a.signal.aborted)).toEqual([true, true, true, false]);
    asked[3].answer({ pending: [] });
    await settled();
    expect(view.getCurrentResult().data).toEqual({ pending: [] });
    stop();
  });

  it('is aborted when the list it refreshes is asked again before its answer (two changes came in)', async () => {
    const view = new QueryObserver(queryClient, list('seed'));
    const stop = view.subscribe(() => {});
    await settled();
    asked[0].answer({ pending: [] });
    await settled();
    void queryClient.invalidateQueries({ queryKey: ['dropped'] });
    await settled();
    void queryClient.invalidateQueries({ queryKey: ['dropped'] });
    await settled();
    expect(asked.map(a => a.signal.aborted)).toEqual([false, true, false]);
    stop();
    await settled();
    expect(asked[2].signal.aborted).toBe(true);  // the view closed: nobody waits for it
  });

  it('is left alone when an action asked for it and waits for the answer', async () => {
    const answer = queryClient.fetchQuery(list('takes'));
    await settled();
    expect(asked[0].signal.aborted).toBe(false);
    asked[0].answer({ pending: [1] });
    expect(await answer).toEqual({ pending: [1] });
  });
});
