// The windows that queue (New task, Enhance, Extend...) take these keys themselves (ui's QueueFooter).
import type { Command } from '../../app/commands';

export const commands: Command[] = [
  { id: 'window.queue', label: 'Queue', area: 'window', keys: ['Ctrl+Enter'], also: 'always', run: () => false },
  { id: 'window.queue_top', label: 'Queue at the top', area: 'window', keys: ['Shift+Enter', 'Ctrl+Shift+Enter'], also: 'always', run: () => false },
];
