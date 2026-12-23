// The gallery's tabs (tabs.ts): each its own look, the open one the gallery's; a new one a copy without the selection.
import { beforeEach, describe, expect, it } from 'vitest';
import type { ImagesPage } from '../../../api/types';
import { session } from '../../../store/session';
import { listSig, ui } from '../../../store/ui';
import { keepList, keptList, startPage } from '../tabPages';
import { closeOthers, closeTab, newTab, openTab, renameTab, tabLabel, useGalleryTabs } from '../tabs';
import { useGalleryPage } from '../useGallery';

const tabs = () => useGalleryTabs.getState().tabs;
const open = () => +ui().gtab;
const page = (n: number) => ({ items: [], total: n }) as unknown as ImagesPage;

beforeEach(() => {
  closeOthers(open());
  renameTab(open(), '');
  ui().set({ q: '', f: {}, sort: 'made', desc: true, group: '', thumb: 200 });
  useGalleryPage.setState({ page: 0 });
});

describe('gallery tabs', () => {
  it('a new tab is a copy of the open one, opened, without its selection, and shown arriving', () => {
    ui().set({ q: 'cat', f: { model: ['a'] }, sort: 'seed' });
    session().set({ picked: new Set([1, 2]), current: 2 });
    const first = open();
    newTab();
    expect(tabs().map(t => t.id)).toEqual([first, open()]);
    expect(open()).not.toBe(first);
    expect(useGalleryTabs.getState().fresh).toBe(open());
    expect([ui().q, ui().f, ui().sort]).toEqual(['cat', { model: ['a'] }, 'seed']);
    expect(session().picked.size).toBe(0);
    expect(session().current).toBeNull();
  });

  it('each tab keeps its own filters, order, card size and page; opening one clears the selection', () => {
    ui().set({ q: 'cat' });
    const a = open();
    newTab();
    const b = open();
    ui().set({ q: 'dog', sort: 'seed', desc: false, thumb: 320 });
    useGalleryPage.setState({ page: 3 });
    session().set({ picked: new Set([7]) });
    openTab(a);
    expect([ui().q, ui().sort, ui().desc, ui().thumb]).toEqual(['cat', 'made', true, 200]);
    expect(useGalleryPage.getState().page).toBe(0);
    expect(session().picked.size).toBe(0);
    expect(tabs().find(t => t.id === b)!.look.q).toBe('dog');
    openTab(b);
    expect([ui().q, ui().sort, ui().desc, ui().thumb]).toEqual(['dog', 'seed', false, 320]);
    expect(useGalleryPage.getState().page).toBe(3);
    expect(startPage(listSig(ui()))).toBe(3);  // its list starts on the page it was on, not the first
    expect(startPage(listSig(ui()))).toBe(0);  // once: the next list starts at its first page
  });

  it('the open tab closed opens the one beside it; the last tab is never closed', () => {
    ui().set({ q: 'one' });
    const a = open();
    newTab();
    ui().set({ q: 'two' });
    const b = open();
    newTab();
    ui().set({ q: 'three' });
    openTab(b);
    closeTab(b);
    expect(tabs().map(t => t.id)).not.toContain(b);
    expect(ui().q).toBe('three');  // the tab after it
    closeTab(open());
    expect([open(), ui().q]).toEqual([a, 'one']);
    closeTab(a);
    expect(tabs()).toHaveLength(1);
  });

  it('a step of the history to a tab closed since changes nothing', () => {
    ui().set({ q: 'here' });
    const a = open();
    ui().set({ gtab: '999' });
    expect([open(), ui().q]).toEqual([a, 'here']);
  });

  it('a tab is named by what it shows, or as its user named it', () => {
    const t = () => tabs().find(v => v.id === open())!;
    expect(tabLabel(t())).toBe('All images');
    ui().set({ f: { collection: ['pets', 'cats'] } });
    expect(tabLabel(t())).toBe('pets +1');
    ui().set({ q: 'red dress' });
    expect(tabLabel(t())).toBe('red dress');
    renameTab(open(), ' Keepers ');
    expect(tabLabel(t())).toBe('Keepers');
  });

  it('a hundred tabs keep the lists of the few used last, and nothing of a closed one', () => {
    for (let k = 0; k < 100; k++) { newTab(); ui().set({ q: `q${k}` }); keepList(`key${k}`, page(k)); }
    expect(tabs()).toHaveLength(101);
    expect([...Array(100).keys()].filter(k => keptList(`key${k}`))).toEqual([95, 96, 97, 98, 99]);
    openTab(tabs().find(t => t.look.q === 'q96')!.id);
    expect(ui().q).toBe('q96');
    expect(keptList('key96')!.total).toBe(96);
    closeTab(open());
    expect(keptList('key96')).toBeNull();
  });
});
