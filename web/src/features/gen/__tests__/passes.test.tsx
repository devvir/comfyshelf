// New task on a schedule split in passes: the passes' settings all at once (the value they share, or Varies), or one
// pass at a time.
import { afterEach, beforeAll, describe, expect, it } from 'vitest';
import { act } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { MantineProvider } from '@mantine/core';
import { PassSettings } from '../parts';

(globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;
let root: Root | null = null, host: HTMLDivElement;
beforeAll(() => {
  window.matchMedia ??= ((q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {} })) as any;
  (globalThis as any).ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} };
});
afterEach(() => { act(() => root?.unmount()); host?.remove(); root = null; });

const SETTINGS = [
  { key: 'steps', label: 'Steps', type: 'int' as const, value: 4 },
  { key: 'switch', label: 'Second pass from step', type: 'int' as const, value: 2 },
  { key: 'cfg@1', label: 'CFG', type: 'float' as const, value: 1, of_pass: 1 },
  { key: 'cfg@2', label: 'CFG', type: 'float' as const, value: 3.5, of_pass: 2 },
];

function render(values: Record<string, any>, changes: [string[], any][]) {
  host = document.createElement('div'); document.body.appendChild(host);
  act(() => { root = createRoot(host); root.render(<MantineProvider>
    <PassSettings settings={SETTINGS} passes={2} shown={k => values[k]} onChange={(keys, v) => changes.push([keys, v])} /></MantineProvider>); });
  return host;
}
const input = (el: HTMLElement, label: string) => el.querySelector(`input[aria-label="${label}"]`) as HTMLInputElement;

describe('PassSettings', () => {
  it('shows what the passes share, Varies where they differ, and one pass alone on its tab', async () => {
    const el = render({ steps: 4, switch: 2, 'cfg@1': 1, 'cfg@2': 3.5 }, []);
    expect(input(el, 'Steps').value).toBe('4');
    expect(input(el, 'Second pass from step').value).toBe('2');
    expect(input(el, 'CFG').value).toBe('');
    expect(input(el, 'CFG').placeholder).toBe('Varies');
    act(() => { (Array.from(el.querySelectorAll('label')).find(l => l.textContent === 'Pass 2') as HTMLElement).click(); });
    expect(input(el, 'CFG').value).toBe('3.5');
  });

  it('a value set with Both goes to every pass', () => {
    const changes: [string[], any][] = [];
    const el = render({ steps: 4, switch: 2, 'cfg@1': 2, 'cfg@2': 2 }, changes);
    expect(input(el, 'CFG').value).toBe('2');
    const cfg = input(el, 'CFG');
    act(() => { cfg.focus(); });
    act(() => { Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')!.set!.call(cfg, '5'); cfg.dispatchEvent(new Event('input', { bubbles: true })); });
    expect(changes.at(-1)).toEqual([['cfg@1', 'cfg@2'], 5]);
  });
});
