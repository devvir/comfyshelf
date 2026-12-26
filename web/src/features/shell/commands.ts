// The commands that work on every tab: going to a tab or a tool, back and forward, the search, a new task, and the
// entries of the menu behind the avatar.
import type { Command } from '../../app/commands';
import { findInTab } from '../../app/find';
import { menuFor } from '../../app/menu';
import { goTab, goTool } from '../../app/nav';
import { BAR_TABS } from '../../app/tabs';
import { tools } from '../../app/tools';
import { accessNow, isRoot } from '../../app/who';
import { apps, closeWork, openApp, workOf } from '../../app/work';
import { ui } from '../../store/ui';
import { MAC, comboOf } from '../../lib/shortcuts';
import { lookOnly } from '../../api/queries';
import { session } from '../../store/session';
import { goBack, goForward, nextTab, staying } from './stay';

/** Keys that are the browser's too (Alt+←, Alt+1): left to it when the user asked for that (Keep browser shortcuts
 *  inside ComfyShelf, off). Other keys the user chose are never the browser's. */
const kept = (keys: string[], act: () => unknown) => ({ keys, run: (e: KeyboardEvent) => staying() || !keys.includes(comboOf(e) ?? '') ? act() : false });
/** Going to another tab works while typing too: a tab with a text in it has the keyboard in a field most of the time.
 *  Not with Alt on a Mac, where it types a sign (Option+2: @ on some keyboards). */
const fromAField = { also: 'typing' } as const, fromAFieldAlt = MAC ? {} : fromAField;
const all = (group: string, list: Omit<Command, 'area' | 'group'>[]): Command[] => list.map(c => ({ ...c, group, area: 'everywhere' }));

export const commands = (): Command[] => [
  ...all('Page', [
    { id: 'page.new_task', label: 'New task', keys: ['N'], run: () => lookOnly() ? false : session().set({ creating: true }) },
    { id: 'page.find', label: 'Search in the tab', keys: ['Ctrl+F', '/'], also: 'typing', run: e => (e.key === '/' && typing(e)) ? false : findInTab() },
    { id: 'page.back', label: 'Back', ...kept(['Alt+ArrowLeft'], goBack), also: 'always' },
    { id: 'page.forward', label: 'Forward', ...kept(['Alt+ArrowRight'], goForward), also: 'always' },
    { id: 'page.close_tab', label: 'Close the work tab', keys: ['Alt+W'], ...fromAFieldAlt, run: () => workOf(ui().tab) ? closeWork(ui().tab) : false },
    { id: 'page.next_tab', label: 'Next tab of the bar', ...kept(['Ctrl+Tab'], () => nextTab(1)), ...fromAField },
    { id: 'page.previous_tab', label: 'Previous tab of the bar', ...kept(['Ctrl+Shift+Tab'], () => nextTab(-1)), ...fromAField },
  ]),
  ...all('Go to', [...BAR_TABS.map((t, i) => ({ id: `go.${t.id}`, label: t.label, ...kept(i < 9 ? [`Alt+${i + 1}`] : [], () => goTab(t.id)), ...fromAFieldAlt })),
    ...apps.all().map(a => ({ id: `go.${a.id}`, label: a.label, run: () => openApp(a.id) }))]),
  ...all('Menu', menuFor(accessNow(), isRoot()).map(m => ({ id: `menu.${m.id}`, label: m.label, keys: m.keys, run: () => m.run() }))),
  ...all('Tools and Library', tools.all().map(t => ({ id: `tool.${t.id}`, label: t.label, run: () => goTool(t.id) }))),
];
const typing = (e: KeyboardEvent) => e.target instanceof Element && !!e.target.closest('input, textarea, select, [contenteditable]');
