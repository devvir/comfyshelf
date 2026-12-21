// What every window that queues work shows above its fields, in this order: the engine when it is not reachable, a
// problem that stops the task, a warning, the files the engine lacks (with Download and Install), the files it loads
// from the archive or backup folder (slower, brought back after), and the last
// error. Each row appears only when there is something to say.
import { errorText } from '../../api/client';
import { useArchive } from '../../api/queries';
import { EngineNotice, FormRow, Notice, type EngineConn, type Needed } from '../../ui';
import { NeededFiles } from '../manager/NeededFiles';

export type TaskNoticesProps = {
  engine?: EngineConn;
  problem?: string | null;
  warning?: string | null;
  missing?: Needed[];
  /** the task cannot be queued while files are missing (Queue is disabled) */
  blocking?: boolean;
  /** model files the job would load from the archive or backup folder: slower this time, brought back after */
  archived?: string[];
  /** read the needs again: a download ended, or the engine came back with a new pack */
  onFilesChanged?: () => void;
  error?: unknown;
};

export function TaskNotices({ engine, problem, warning, missing = [], archived = [], blocking = true, onFilesChanged = () => {}, error }: TaskNoticesProps) {
  const store = `${useArchive().data?.role ?? 'archive'} folder`;
  return <>
    {engine && !engine.ok && <FormRow full><EngineNotice conn={engine} /></FormRow>}
    {problem && <FormRow full><Notice>{problem}</Notice></FormRow>}
    {warning && <FormRow full><Notice tone="warn">{warning}</Notice></FormRow>}
    {missing.length > 0 && <FormRow full><NeededFiles items={missing} blocking={blocking} changed={onFilesChanged} /></FormRow>}
    {archived.length > 0 && <FormRow full><Notice tone="info">{archived.length === 1
      ? `${archived[0]} is in the ${store}. This job loads it from there, which takes longer. ${archived[0]} is then copied back to a main model folder in the background.`
      : `${archived.join(', ')} are in the ${store}. This job loads them from there, which takes longer. These models are then copied back to a main model folder in the background.`}</Notice></FormRow>}
    {error != null && <FormRow full><span className="bad">{typeof error === 'string' ? error : errorText(error)}</span></FormRow>}
  </>;
}

/** A model file the engine lacks, as the server lists it (file, folder, where to get it), for TaskNotices. */
export const neededModel = (m: { file: string; folder?: string | null; url?: string | null }): Needed =>
  ({ name: m.file.split('/').pop()!, url: m.url ?? '', where: m.folder ? `models/${m.folder}` : 'models' });
