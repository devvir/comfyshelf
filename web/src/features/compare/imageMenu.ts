// Comparing is of pictures (a slider between two, their differences): a video has no one picture to lay over another.
import type { ImageAction } from '../../app/imageMenu';
import { isPicture } from '../../lib/format';
import { compareWith } from '../../store/session';

export const imageMenu: ImageAction[] = [{
  id: 'compare', label: 'Compare', keys: ['C'], order: 50, looks: true,
  entry: (it, picked) => {
    const other = picked.length === 2 && picked.includes(it) ? picked.find(x => x.id !== it.id)! : null;
    if (!isPicture(it.path) || (other && !isPicture(other.path))) return null;
    return other ? { label: 'Compare these 2', run: () => compareWith(it, other) } : { label: 'Compare with...', title: 'Choose the second image', run: () => compareWith(it) };
  },
  button: picked => picked.length === 2 && !picked.some(x => x.making || !isPicture(x.path)) ? { label: 'Compare', run: () => compareWith(picked[0], picked[1]) } : null,
}];
