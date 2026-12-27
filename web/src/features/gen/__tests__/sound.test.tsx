// New task's Sound row: a file chosen is kept by the server, and what the server answers is what the task is queued with.
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest';
import { act } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { MantineProvider } from '@mantine/core';
import { SoundRow, type Sound } from '../SoundRow';

(globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;
let root: Root | null = null, host: HTMLDivElement;
beforeAll(() => {
  window.matchMedia ??= ((q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {} })) as any;
  (globalThis as any).ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} };
});
afterEach(() => { act(() => root?.unmount()); host?.remove(); root = null; vi.restoreAllMocks(); });

describe('the Sound row', () => {
  it('keeps the file chosen and gives what the server calls it', async () => {
    const asked: string[] = [];
    vi.stubGlobal('fetch', vi.fn(async (url: string) => { asked.push(url); return new Response(JSON.stringify({ id: '0123456789abcdef.mp3', label: 'My song.mp3' }), { status: 200 }); }));
    let got: Sound | null = null;
    host = document.body.appendChild(document.createElement('div'));
    root = createRoot(host);
    const show = () => act(() => root!.render(<MantineProvider><SoundRow value={got} onChange={s => { got = s; }} /></MantineProvider>));
    show();
    expect(host.textContent).toContain('None chosen');
    const input = host.querySelector<HTMLInputElement>('input[type=file]')!;
    Object.defineProperty(input, 'files', { value: [new File(['x'], 'My song.mp3', { type: 'audio/mpeg' })], configurable: true });
    await act(async () => { input.dispatchEvent(new Event('change', { bubbles: true })); await new Promise(r => setTimeout(r, 0)); });
    expect(asked).toEqual(['/api/sounds?name=My+song.mp3']);
    expect(got).toEqual({ id: '0123456789abcdef.mp3', label: 'My song.mp3' });
    show();
    expect(host.textContent).toContain('My song.mp3');
    expect(host.textContent).toContain('Change...');
  });
});
