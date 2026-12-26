// A change reaches the server though its page is closed at once (client.ts).
import { afterEach, expect, test, vi } from 'vitest';
import { client } from '../client';

const sent: Request[] = [];
const ask = (method: 'GET' | 'POST', body?: object) => (client as unknown as Record<string, (path: string, init: object) => Promise<unknown>>)[method]!('/api/x', { baseUrl: 'http://localhost', body });
afterEach(() => { vi.unstubAllGlobals(); sent.length = 0; });

test('small changes outlive the page; what is read, and what is too large for the browser to keep, does not', async () => {
  vi.stubGlobal('fetch', (r: Request) => { sent.push(r); return Promise.resolve(new Response('{}', { headers: { 'content-type': 'application/json' } })); });
  await ask('POST', { rating: 4 });
  await ask('POST');
  await ask('GET');
  await ask('POST', { text: 'x'.repeat(5000) });
  expect(sent.map(r => r.keepalive)).toEqual([true, true, false, false]);
});
