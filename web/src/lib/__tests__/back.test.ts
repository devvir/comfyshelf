// The browser's Back and the layers opened over the page (lib/back.ts): one step each, taken back in order, also when
// a layer opens before a step taken back has gone.
import { act, createElement } from 'react';
import { createRoot } from 'react-dom/client';
import { describe, expect, it } from 'vitest';
import { useBackCloses } from '../back';

(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true;
const settle = () => act(() => new Promise(r => setTimeout(r, 30)));  // history.back() takes effect later (popstate)

/** A layer over the page, open or not; closing it from Back is counted. */
function layer() {
  const root = createRoot(document.createElement('div'));
  const it = { backs: 0, show: (open: boolean) => act(() => root.render(createElement(Layer, { open, close: () => { it.backs++; } }))) };
  return it;
}
function Layer({ open, close }: { open: boolean; close: () => void }) {
  useBackCloses(open, close);
  return null;
}

describe('Back', () => {
  it('a layer opened while one closed from the page is still taking its step back keeps a step of its own', async () => {
    const a = layer(), b = layer();
    await a.show(true);
    const start = history.length;
    await a.show(false);  // closed from the page: its step is taken back, later
    await b.show(true);   // opened before that has happened
    await settle();
    expect((history.state as { layers?: number } | null)?.layers).toBe(1);  // the new layer has its step
    expect(history.length).toBe(start);
    act(() => history.back());  // the user's Back: the new layer closes, nothing else
    await settle();
    expect([a.backs, b.backs]).toEqual([0, 1]);
  });

  it('two layers closed together from the page take both their steps back: the next Back is not lost', async () => {
    history.pushState({ tab: 'before' }, '');  // a page before: where the next Back must go
    const panel = layer(), stack = layer();
    await panel.show(true);
    await stack.show(true);
    expect((history.state as { layers?: number }).layers).toBe(2);
    await act(async () => { await panel.show(false); await stack.show(false); });  // Esc on the side panel: the stack it opened closes with it
    await settle();
    expect((history.state as { layers?: number; tab?: string }).layers ?? 0).toBe(0);  // no step of theirs is left
    expect((history.state as { tab?: string }).tab).toBe('before');
    await act(async () => { await stack.show(false); await panel.show(false); });  // (and in the other order: nothing open, nothing moves)
    await settle();
    expect((history.state as { layers?: number }).layers ?? 0).toBe(0);
  });

  it('the same, in the other order', async () => {
    history.pushState({ tab: 'before 2' }, '');
    const panel = layer(), stack = layer();
    await panel.show(true);
    await stack.show(true);
    await act(async () => { await stack.show(false); await panel.show(false); });
    await settle();
    expect((history.state as { layers?: number }).layers ?? 0).toBe(0);
    expect((history.state as { tab?: string }).tab).toBe('before 2');
  });
});
