// The image's place in the list, on the side panel's buttons: 100/1000. A click asks for a number and goes there, to
// come back to where one was.
import { askText, Button } from '../../ui';
import { goTo, usePlace } from './places';

export function Place({ id }: { id: number | null }) {
  const p = usePlace(id);
  if (!p) return null;
  const go = async () => {
    const n = await askText({ title: 'Go to image', action: 'Go', input: { label: `Number, from 1 to ${p.of}`, value: String(p.at) } });
    if (n && Number.isFinite(+n)) goTo(+n);
  };
  // as wide for the first as for the last: the buttons beside it stay where they are from one image to the next
  return <Button size="sm" px={8} title="Place in the list. Click to go to another" aria-label={`Image ${p.at} of ${p.of}`} data-place onClick={() => void go()}
    style={{ fontVariantNumeric: 'tabular-nums' }}><span style={{ minWidth: `${2 * String(p.of).length + 1}ch` }}>{p.at}/{p.of}</span></Button>;
}
