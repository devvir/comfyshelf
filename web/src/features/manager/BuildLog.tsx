// What the builder is doing or last did (an engine build, an import): its name, and its log in a window.
import { useBuild } from '../../api/queries';
import { Dialog, TextBlock } from '../../ui';

const TASK: Record<string, [string, string]> = { build: ['Rebuilding the engine', 'Engine build'], import: ['Bringing in ComfyUI', 'Import'], engine: ['Engine', 'Engine'] };
export const task = (t: string | null | undefined) => TASK[t ?? 'build'] ?? TASK.build;

export function BuildLog({ opened, onClose }: { opened: boolean; onClose: () => void }) {
  const { data: b } = useBuild();
  return <Dialog opened={opened} onClose={onClose} title={task(b?.task)[1]} subtitle={b?.running ? b.step ?? '' : b?.ok ? 'done' : b?.ok === false ? 'failed' : ''} size={900}>
    <TextBlock maxHeight="65vh" follow>{b?.log.length ? b.log.join('\n') : 'No build yet'}</TextBlock>
  </Dialog>;
}

