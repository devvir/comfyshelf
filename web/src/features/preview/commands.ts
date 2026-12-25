// The live preview's commands: Everywhere's for the job running, and its own keys while it is what is being used.
import type { Command } from '../../app/commands';
import { closePreview, openPreview, previewOpen } from '../../store/session';
import { cancelTask, newTaskFromRunning, runningId, showRunning } from './comfy';

const job = 'Running job';
export const commands: Command[] = [
  { id: 'preview.details', label: 'Show the job in the side panel', area: 'preview', keys: ['Enter'], run: showRunning },
  { id: 'preview.new_task', label: 'New task from the job', area: 'preview', keys: ['Space'], run: newTaskFromRunning },
  { id: 'running.preview', label: 'Live preview, open or minimise', area: 'everywhere', group: job, run: () => previewOpen() ? closePreview() : openPreview() },
  { id: 'running.details', label: 'Show in the side panel', area: 'everywhere', group: job, run: showRunning },
  { id: 'running.new_task', label: 'New task from it', area: 'everywhere', group: job, run: newTaskFromRunning },
  { id: 'running.cancel', label: 'Cancel it', area: 'everywhere', group: job, run: () => void cancelTask(runningId()) },
];
