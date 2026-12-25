// What the engine is doing now, in a few words, for the preview's closed forms (the status bar's item, a phone's
// pill): a glance tells where the job is (Sampling 4/20, VAE decode...).
import { useStatus } from '../../api/queries';

export function usePreviewDoing(): { queued: number; doing: string } {
  const { data: st } = useStatus();
  const t = st?.ok ? st.task : null, pr = st?.live?.progress;
  const steps = pr && pr.max ? `${pr.value}/${pr.max}` : '';
  const doing = t?.running && pr ? [pr.stage ?? pr.node_title, steps].filter(Boolean).join(' ') : t?.running ? 'Running' : '';
  return { queued: st?.ok ? st.running + st.pending : 0, doing };
}

/** The job's picture as width over height ("832×1216"), or null when it is not known. */
export function aspectOf(size: string | null | undefined): number | null {
  const m = /(\d+)\s*[x×]\s*(\d+)/.exec(size ?? '');
  return m && +m[1] > 0 && +m[2] > 0 ? +m[1] / +m[2] : null;
}
