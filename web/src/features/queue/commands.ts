// The Queue's commands: moving through the list, and what its jobs' menu does, on the jobs selected.
import type { Command } from '../../app/commands';
import { inMenu } from '../attributes/Edit';
import { known } from '../attributes/api';
import { queueKeys } from './QueueView';

const act = (id: string) => (e: KeyboardEvent) => e.repeat ? undefined : queueKeys.act(id);
const HERE: Omit<Command, 'area'>[] = [
  { id: 'queue.up', label: 'Up', group: 'Move and select', keys: ['ArrowUp'], run: () => queueKeys.walk(-1, false) },
  { id: 'queue.down', label: 'Down', group: 'Move and select', keys: ['ArrowDown'], run: () => queueKeys.walk(1, false) },
  { id: 'queue.select_up', label: 'Select up', group: 'Move and select', keys: ['Shift+ArrowUp'], run: () => queueKeys.walk(-1, true) },
  { id: 'queue.select_down', label: 'Select down', group: 'Move and select', keys: ['Shift+ArrowDown'], run: () => queueKeys.walk(1, true) },
  { id: 'queue.select_all', label: 'Select all on the page', group: 'Move and select', keys: ['Ctrl+A'], run: queueKeys.selectAll },
  { id: 'queue.select_everything', label: 'Select all on every page', group: 'Move and select', keys: ['Ctrl+Shift+A'], run: queueKeys.selectEverything },
  { id: 'queue.earlier', label: 'Run earlier', group: 'Selected jobs', keys: ['Alt+ArrowUp'], run: () => queueKeys.move('up') },
  { id: 'queue.later', label: 'Run later', group: 'Selected jobs', keys: ['Alt+ArrowDown'], run: () => queueKeys.move('down') },
  { id: 'queue.top', label: 'Move to top', group: 'Selected jobs', keys: ['Alt+Home'], run: act('queue.top') },
  { id: 'queue.bottom', label: 'Move to bottom', group: 'Selected jobs', keys: ['Alt+End'], run: act('queue.bottom') },
  { id: 'queue.details', label: 'Open the side panel', group: 'Selected jobs', keys: ['Enter'], run: queueKeys.details },
  { id: 'queue.new_task', label: 'New task', group: 'Selected jobs', keys: ['Space'], run: act('queue.new_task') },
  { id: 'queue.canvas', label: 'Open in canvas', group: 'Selected jobs', keys: ['O'], run: act('queue.canvas') },
  { id: 'queue.anyway', label: 'Send anyway', group: 'Selected jobs', run: act('queue.anyway') },
  { id: 'queue.cancel', label: 'Cancel', group: 'Selected jobs', keys: ['Delete'], run: act('queue.cancel') },
  { id: 'queue.pause', label: 'Pause or resume the queue', group: 'Queue', keys: ['P'], run: queueKeys.pause },
];

export const commands = (): Command[] => [...HERE,
  { id: 'queue.attributes', label: 'Attributes', group: 'Selected jobs', keys: ['A'], run: act('image.attributes') },
  ...inMenu(known()).map(a => ({ id: `queue.attribute.${a.id}`, label: a.label, group: 'Selected jobs', run: act(`image.attribute.${a.id}`) })),
].map(c => ({ ...c, area: 'queue' }));
