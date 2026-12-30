// Steps of the top bar's New task between choosing a file and choosing what to make of it: something done to the file
// first (a video cut to the part to work on). Each can be skipped. A feature that has one has a taskStep.tsx exporting
// `taskSteps` (TaskStep[]), found here by its file name, or from an extension's `taskSteps`. A new step is one new file.
import type { ComponentType, ReactNode } from 'react';
import type { ImageDetail } from '../api/types';
import { byOrder, point } from '../lib/points';

export interface TaskStep {
  id: string;
  /** Said above the step: what it is for ("Trim the video"). */
  title: string;
  /** Among the steps a file has, first to last, smallest first. */
  order: number;
  /** Whether this file has the step at all. */
  when: (it: ImageDetail) => boolean;
  /** The step. next(id): done, the task goes on with this file of the gallery (the step made another: a trimmed
   *  video); next(): skipped, the file as it is. foot: the window's own buttons (Back, Skip) with the step's beside
   *  them, so every step ends the same way. */
  View: ComponentType<{ it: ImageDetail; next: (id?: number) => void; foot: (primary: ReactNode) => ReactNode }>;
}

const found = import.meta.glob<{ taskSteps: TaskStep[] }>('../features/*/taskStep.tsx', { eager: true });

export const taskSteps = point<TaskStep>('taskSteps', Object.values(found).flatMap(m => m.taskSteps), byOrder);
