// What every window that queues work shows above its fields, in this order: the engine when it is not reachable, a
// problem that stops the task, a warning, the files the engine lacks (with Download and Install), and the last
// error. Each row appears only when there is something to say.
import { errorText } from '../../api/client';
import { EngineNotice, FormRow, Notice, type EngineConn, type Needed } from '../../ui';
import { NeededFiles } from '../manager/NeededFiles';

export type TaskNoticesProps = {
  engine?: EngineConn;
  problem?: string | null;
  warning?: string | null;
  missing?: Needed[];
  /** the task cannot be queued while files are missing (Queue is disabled) */
  blocking?: boolean;
  /** read the needs again: a download ended, or the engine came back with a new pack */
  onFilesChanged?: () => void;
  error?: unknown;
};

export function TaskNotices({ engine, problem, warning, missing = [], blocking = true, onFilesChanged = () => {}, error }: TaskNoticesProps) {
  return <>
    {engine && !engine.ok && <FormRow full><EngineNotice conn={engine} /></FormRow>}
    {problem && <FormRow full><Notice>{problem}</Notice></FormRow>}
    {warning && <FormRow full><Notice tone="warn">{warning}</Notice></FormRow>}
    {missing.length > 0 && <FormRow full><NeededFiles items={missing} blocking={blocking} changed={onFilesChanged} /></FormRow>}
    {error != null && <FormRow full><span className="bad">{typeof error === 'string' ? error : errorText(error)}</span></FormRow>}
  </>;
}

/** A model file the engine lacks, as the server lists it (file, folder, where to get it), for TaskNotices. */
export const neededModel = (m: { file: string; folder?: string | null; url?: string | null }): Needed =>
  ({ name: m.file.split('/').pop()!, url: m.url ?? '', where: m.folder ? `models/${m.folder}` : 'models' });
