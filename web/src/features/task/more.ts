// Which settings of a queueing window (New task, Enhance) wait in More settings: the user's choice
// (new_task.window.more), read live, so a change in Settings shows in an open window at once.
import { usePref } from '../../api/queries';

/** A setting's field, as More settings groups them: a pass's steps are steps, every text encoder is encoders. */
export const fieldOf = (key: string) => { const base = key.split('@')[0]; return base.startsWith('text_encoder') ? 'encoders' : base; };

/** Whether a setting (by its key) goes in More settings. */
export function useInMore(): (key: string | undefined) => boolean {
  const more = usePref<string[]>('new_task.window.more') ?? [];
  return key => !!key && more.includes(fieldOf(key));
}
