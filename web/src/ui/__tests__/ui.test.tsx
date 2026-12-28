// The shared behaviour the views count on: the dropdown's select-all and auto entry, the form row's hint line
// and Auto, the queue button's Shift.
import { afterEach, beforeAll, describe, expect, it, vi } from 'vitest';
import { act } from 'react';
import { createRoot, type Root } from 'react-dom/client';
import { MantineProvider } from '@mantine/core';
import { AutoButton, ConfirmHost, Dropdown, FormRow, LoraList, NodeField, NumberField, QueueButton, ValueField, ask, asking, dragGhost } from '..';

(globalThis as any).IS_REACT_ACT_ENVIRONMENT = true;
let root: Root | null = null, host: HTMLDivElement;
beforeAll(() => {  // what jsdom lacks and Mantine uses
  window.matchMedia ??= ((q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {} })) as any;
  (globalThis as any).ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} };
  window.HTMLElement.prototype.scrollIntoView ??= () => {};
});
afterEach(() => { act(() => root?.unmount()); host?.remove(); root = null; });
function render(ui: React.ReactNode) {
  host = document.createElement('div'); document.body.appendChild(host);
  act(() => { root = createRoot(host); root.render(<MantineProvider>{ui}</MantineProvider>); });
  return host;
}
const frame = () => act(() => new Promise(r => requestAnimationFrame(() => r(null))));

describe('Dropdown', () => {
  it('under a finger, a short list is chosen from and brings up no keyboard; a list long enough to narrow still takes typing', () => {
    const was = window.matchMedia;
    window.matchMedia = ((q: string) => ({ ...was(q), matches: q.includes('pointer: coarse') })) as typeof window.matchMedia;
    try {
      const short = render(<Dropdown searchable value="a" onChange={() => {}} data={['a', 'b']} aria-label="short" />);
      expect(short.querySelector('input[aria-label="short"]')!.getAttribute('inputmode')).toBe('none');
      const long = render(<Dropdown value="m0" onChange={() => {}} data={Array.from({ length: 400 }, (_, i) => `m${i}`)} aria-label="long" />);
      expect(long.querySelector('input[aria-label="long"]')!.getAttribute('inputmode')).toBeNull();
    } finally { window.matchMedia = was; }
    const mouse = render(<Dropdown searchable value="a" onChange={() => {}} data={['a', 'b']} aria-label="mouse" />);
    expect(mouse.querySelector('input[aria-label="mouse"]')!.getAttribute('inputmode')).toBeNull();
  });
  it('selects its text on click when searchable, so typing replaces it', async () => {
    const el = render(<Dropdown searchable value="juggernautXL" onChange={() => {}} data={['juggernautXL', 'sdxl_base']} aria-label="m" />);
    const input = el.querySelector('input[aria-label="m"]') as HTMLInputElement;
    act(() => { input.focus(); input.click(); });
    await frame();
    expect([input.selectionStart, input.selectionEnd]).toEqual([0, 'juggernautXL'.length]);
  });
  it('a value named twice is listed once, and the window lives', () => {
    const el = render(<Dropdown value="txt2img" onChange={() => {}} data={['txt2img', 'txt2img', { group: 'More', items: ['txt2img', 'fast'] }]} aria-label="w" />);
    expect((el.querySelector('input[aria-label="w"]') as HTMLInputElement).value).toBe('txt2img');
  });

  it("shows the auto entry for '' and lists a value that isn't among the options", () => {
    const el = render(<Dropdown value="" auto="Each image's own" onChange={() => {}} data={['a']} aria-label="m" />);
    expect((el.querySelector('input[aria-label="m"]') as HTMLInputElement).value).toBe("Each image's own");
    const gone = render(<Dropdown value="gone.safetensors" onChange={() => {}} data={['a']} aria-label="g" />);
    expect((gone.querySelector('input[aria-label="g"]') as HTMLInputElement).value).toBe('gone.safetensors');
  });

  it('builds its entries as it opens, not while closed, and of a very long list the first few hundred', async () => {
    const files = Array.from({ length: 1500 }, (_, i) => `model_${String(i).padStart(4, '0')}.safetensors`);
    const el = render(<Dropdown value={files[900]} onChange={() => {}} data={files} aria-label="big" />);
    const input = el.querySelector('input[aria-label="big"]') as HTMLInputElement;
    expect(input.value).toBe(files[900]);                              // the chosen one shows, of a closed list
    const mine = () => [...document.querySelectorAll('[role="option"]')].map(o => o.textContent ?? '').filter(t => /^model_|more:/.test(t));
    expect(mine().length).toBeLessThanOrEqual(1);                      // closed: at most the chosen one
    act(() => { input.focus(); input.click(); });
    await frame();
    const shown = mine();
    expect(shown.length).toBe(301);                                    // 300 of them, and the line that says the rest
    expect(shown.at(-1)).toBe('1,200 more: type to narrow');
  });
});

describe('FormRow', () => {
  it('keeps a hint line when given one (Saved replaces it), none otherwise', () => {
    const el = render(<><FormRow label="A" hint="">x</FormRow><FormRow label="B">y</FormRow><FormRow label="C" hint="h" status={{ ok: true }}>z</FormRow></>);
    const texts = [...el.querySelectorAll('p')].map(p => p.textContent);
    expect(texts).toEqual(['', 'Saved']);
  });
  it("Auto keeps its place while it's hidden", () => {
    const el = render(<AutoButton active={false} title="Back to 1" onClick={() => {}} />);
    expect((el.querySelector('button') as HTMLButtonElement).style.visibility).toBe('hidden');
  });
});

describe('QueueButton', () => {
  it('queues at the top on Shift+click', () => {
    const onQueue = vi.fn();
    const el = render(<QueueButton label="Queue" onQueue={onQueue} />);
    const b = el.querySelector('button')!;
    act(() => { b.dispatchEvent(new MouseEvent('click', { bubbles: true })); b.dispatchEvent(new MouseEvent('click', { bubbles: true, shiftKey: true })); });
    expect(onQueue.mock.calls).toEqual([[false], [true]]);
  });
  it('has a button of its own to queue at the top', () => {
    const onQueue = vi.fn();
    const el = render(<QueueButton label="Queue" onQueue={onQueue} />);
    act(() => { el.querySelector('button[aria-label="Queue at the top"]')!.dispatchEvent(new MouseEvent('click', { bubbles: true })); });
    expect(onQueue.mock.calls).toEqual([[true]]);
  });
});


describe('ask', () => {
  it('resolves with the button chosen, and stays asking until that event is over', async () => {
    render(<ConfirmHost />);
    let answer: Promise<boolean>;
    act(() => { answer = ask({ title: 'Delete 2 images?', action: 'Delete', danger: true }); });
    await frame();
    const buttons = [...document.querySelectorAll('button')].filter(b => ['Cancel', 'Delete'].includes(b.textContent || ''));
    expect(buttons.map(b => b.textContent)).toEqual(['Cancel', 'Delete']);
    act(() => { buttons[1].click(); });
    expect(await answer!).toBe(true);
    expect(asking()).toBe(true);
    await act(() => new Promise(r => setTimeout(r, 5)));
    expect(asking()).toBe(false);
  });
});

describe('dragGhost', () => {
  it('drags a miniature beside the cursor, not the image', () => {
    const img = Object.assign(document.createElement('img'), { src: 'data:,' });
    Object.defineProperties(img, { complete: { value: true }, naturalWidth: { value: 1024 }, naturalHeight: { value: 1536 } });
    let ghost: HTMLElement | undefined, at: number[] = [];
    const e = { dataTransfer: { setDragImage: (el: HTMLElement, x: number, y: number) => { ghost = el; at = [x, y]; } } } as unknown as React.DragEvent;
    dragGhost(e, { img });
    const c = ghost!.querySelector('canvas')!;
    expect([c.style.width, c.style.height]).toEqual(['32px', '48px']);
    expect(at[0]).toBeLessThan(0);
  });
});

describe('NumberField', () => {
  it('selects its number when entered, so typing replaces it', async () => {
    const el = render(<NumberField kind="size" value={1024} onChange={() => {}} />).querySelector('input')!;
    act(() => el.focus());
    await act(() => new Promise(r => setTimeout(r, 10)));  // the input library handles focus a tick later
    expect([el.selectionStart, el.selectionEnd]).toEqual([0, el.value.length]);
  });
  it('stays empty while emptied, so a number typed after a cut replaces it; the view hears the empty field on leaving', async () => {
    const { useState } = await import('react');
    const heard: (number | string)[] = [];
    function Size() {  // a view that turns anything but a number into 0, as a careless one would
      const [w, setW] = useState(1216);
      return <NumberField kind="size" value={w} aria-label="w" onChange={v => { heard.push(v); setW(Number(v) || 0); }} />;
    }
    const el = render(<Size />).querySelector('input')!;
    const type = (text: string) => act(() => {
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value')!.set!.call(el, text);
      el.dispatchEvent(new Event('input', { bubbles: true }));
    });
    act(() => el.focus());
    type('');
    expect(el.value).toBe('');
    type('832');
    expect(el.value).toBe('832');
    expect(heard).toEqual([832]);
    type('');
    act(() => el.blur());
    expect(heard).toEqual([832, '']);
  });
});

describe('LoraList', () => {
  it('locks a LoRA the workflow needs, until its lock is opened', () => {
    const heard: unknown[] = [];
    const el = render(<LoraList names={['a', 'b']} value={[{ name: 'a', strength: 1, needed: true }, { name: 'b', strength: 1 }]} onChange={v => heard.push(v)} onCommit={v => heard.push(v)} />);
    expect(el.querySelectorAll('[aria-label="Remove"]').length).toBe(1);
    expect([...el.querySelectorAll<HTMLInputElement>('input[aria-label="LoRA"]')].map(i => i.disabled)).toEqual([true, false]);
    act(() => el.querySelector<HTMLElement>('[aria-label="Unlock"]')!.click());
    expect(heard).toEqual([[{ name: 'a', strength: 1, needed: false }, { name: 'b', strength: 1 }]]);
  });
});

describe('an input as ComfyUI declares it', () => {
  for (const [look, Field] of [['in a window', ValueField], ['on a node', NodeField]] as const) {
    it(`${look}: a number picked in a list stays a number`, () => {
      const heard: unknown[] = [];
      const el = render(<Field s={{ name: 'size', kind: 'COMBO', options: [512, 768] }} value={512} onChange={v => heard.push(v)} />);
      act(() => el.querySelector('input')!.click());
      act(() => ([...document.querySelectorAll('[role="option"]')].find(o => o.textContent === '768') as HTMLElement).click());
      expect(heard).toEqual([768]);
    });
    it(`${look}: a switch says its own words`, () => {
      const el = render(<Field s={{ name: 'tiled', kind: 'BOOLEAN', on: 'Tiled', off: 'Whole' }} value onChange={() => {}} />);
      expect(el.querySelector('input')!.getAttribute('aria-label')).toBe('Tiled');
    });
  }
});

describe('API types', () => {
  it('were generated from the current API description (npm run api)', async () => {
    const { createHash } = await import('node:crypto');
    const { readFileSync } = await import('node:fs');
    const spec = readFileSync('src/api/openapi.json');  // vitest runs in web/
    expect(readFileSync('src/api/schema.hash', 'utf8').trim()).toBe(createHash('sha256').update(spec).digest('hex'));
  });
});
