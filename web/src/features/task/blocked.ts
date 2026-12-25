// Why a window cannot queue yet, in one sentence for its footer (QueueFooter's why), so a disabled Queue button always
// says what to do. The details are in the notices above (TaskNotices); this names which one stops it.

export interface Blockers {
  /** The engine answers. */
  engine?: boolean;
  /** What ComfyUI would refuse in the workflow. */
  problem?: string | null;
  /** Files the job needs and the engine does not have. */
  missing?: number;
  /** A place still to click on a picture (a person's face): its name. */
  unpicked?: string | null;
  /** A prompt only the user can write, still empty. */
  unwritten?: boolean;
}

export function whyBlocked({ engine = true, problem, missing = 0, unpicked, unwritten }: Blockers): string | null {
  if (!engine) return 'ComfyUI is not reachable. Queue works again once ComfyUI answers.';
  if (missing) return missing === 1 ? 'Download the missing file above first.' : 'Download the missing files above first.';
  if (problem) return 'ComfyUI cannot run this workflow. The reason is above.';
  if (unpicked) return `Click the ${unpicked.toLowerCase()} on the first frame.`;
  if (unwritten) return 'Write the prompt first.';
  return null;
}
