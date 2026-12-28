// public/sw-offline.js: what the worker keeps for the page without a connection, and what it never touches.
import { describe, expect, it } from 'vitest';
// @ts-expect-error a plain script, loaded by the service worker: no types
import worker from '../../../public/sw-offline.js';

const HERE = 'https://shelf.example';
const kind = (path: string, o: { method?: string; headers?: Record<string, string>; origin?: string } = {}) =>
  worker.kindOf(o.method ?? 'GET', new URL(path, o.origin ?? HERE), HERE, new Headers(o.headers ?? {}));

describe('what the worker does with a request', () => {
  it('keeps the page and its code, and what the server answered', () => {
    expect([kind('/'), kind('/assets/index-abc.js'), kind('/src/main.tsx')]).toEqual(['page', 'page', 'page']);
    expect([kind('/api/images?limit=100'), kind('/api/images/12'), kind('/api/facets/tag')]).toEqual(['answer', 'answer', 'answer']);
  });
  it('never answers who is signed in from memory, nor touches the live stream', () => {
    expect([kind('/api/access'), kind('/api/events?since=1'), kind('/api/jobs', { headers: { accept: 'text/event-stream' } })]).toEqual([null, null, null]);
  });
  it('leaves files to the browser, which keeps each for good by its version, and parts of a video as asked', () => {
    expect([kind('/api/images/12/file?v=ab12'), kind('/api/images/12/thumb?v=ab12'), kind('/api/images/12', { headers: { range: 'bytes=0-' } })]).toEqual([null, null, null]);
  });
  it('leaves every change, and other sites, alone', () => {
    expect([kind('/api/queue', { method: 'POST' }), kind('/api/images/12', { method: 'DELETE' }), kind('/x.js', { origin: 'https://elsewhere.example' })]).toEqual([null, null, null]);
  });
});
