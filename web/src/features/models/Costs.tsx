// What a model file costs on this machine (app/costs.py): nothing to see for one that fits, but for the size's own
// tooltip; a mark on one that needs more memory than there is.
import { Tag } from '../../ui';

export const Costs = ({ cost, heavy }: { cost?: string | null; heavy?: boolean }) =>
  cost && heavy ? <span data-heavy><Tag tone="warn" title={cost}>Needs more memory</Tag></span> : null;
