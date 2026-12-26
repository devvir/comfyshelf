// What the builder is doing or last did (an engine build, an import, an update...): its name, and its log in a window.
import { useBuild } from '../../api/queries';
import { Dialog, TextBlock } from '../../ui';

// every task the builder starts (builder.py, _start): what it is doing, its log's name, and how it failed
const TASK: Record<string, { doing: string; log: string; failed: string }> = {
  build: { doing: 'Rebuilding the engine', log: 'Engine build', failed: 'The last build failed' },
  import: { doing: 'Importing ComfyUI', log: 'Import', failed: 'The import failed' },
  engine: { doing: 'Starting or stopping the engine', log: 'Engine', failed: 'The engine could not be started or stopped' },
  update: { doing: 'Updating ComfyShelf', log: 'Update', failed: 'The update failed' },
  output: { doing: 'Moving the output folder', log: 'Output folder', failed: 'The output folder could not be moved' },
  folder: { doing: 'Setting a model folder', log: 'Model folder', failed: 'The model folder could not be set' },
  cards: { doing: 'Changing the GPUs in use', log: 'GPUs', failed: 'The GPUs could not be changed' },
  side: { doing: "Setting up Inspect's engines", log: "Inspect's engines", failed: "Inspect's engines could not be set up" },
  extensions: { doing: 'Setting up containers of extensions', log: 'Extensions', failed: 'The containers of an extension could not be set up' },
  hadm: { doing: 'Setting up HADM', log: 'HADM', failed: 'HADM could not be set up' },
  remote: { doing: 'Changing remote access', log: 'Remote access', failed: 'Remote access could not be changed' },
  tailscale: { doing: 'Setting up Tailscale', log: 'Tailscale', failed: 'Tailscale could not be set up' },
};
const OTHER = { doing: 'Working', log: 'Log', failed: 'The last task failed' };
export const task = (t: string | null | undefined) => t ? TASK[t] ?? OTHER : TASK.build;
export const failedText = (t: string | null | undefined) => task(t).failed;

export function BuildLog({ opened, onClose }: { opened: boolean; onClose: () => void }) {
  const { data: b } = useBuild();
  return <Dialog opened={opened} onClose={onClose} title={task(b?.task).log} subtitle={b?.running ? b.step ?? '' : b?.ok ? 'done' : b?.ok === false ? 'failed' : ''} size={900}>
    <TextBlock maxHeight="65vh" follow>{b?.log.length ? b.log.join('\n') : 'No build yet'}</TextBlock>
  </Dialog>;
}

