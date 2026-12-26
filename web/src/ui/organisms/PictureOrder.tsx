// Pictures one thing is made from, side by side with what each is under it (Picture 1, First frame): put in order by
// dragging a picture, or its handle, which the arrow keys move too. The names stay where they are: the pictures move.
import { IconButton } from '../atoms';
import { SortHandle, useSortable } from './Sortable';
import s from './PictureOrder.module.css';

/** onRemove: each can be taken out. */
export function PictureOrder({ pictures, name, onOrder, onRemove }: { pictures: { id: number; thumb: string | null }[]; name: (at: number) => string; onOrder: (ids: number[]) => void; onRemove?: (id: number) => void }) {
  const order = useSortable(pictures.map(p => String(p.id)), ids => onOrder(ids.map(Number)), 'x');
  return <ol className={s.list}>
    {order.ids.map((id, i) => <li key={id} className={s.item} {...order.row(id)} {...order.grab(id)}>
      <img className={s.picture} src={pictures.find(p => String(p.id) === id)?.thumb ?? undefined} alt="" draggable={false} />
      <span className={s.name}><SortHandle {...order.handle(id, `Move ${name(i).toLowerCase()}`)} />{name(i)}
        {onRemove && <IconButton icon="close" label={`Remove ${name(i).toLowerCase()}`} size={18} iconSize={12} onClick={() => onRemove(Number(id))} />}</span>
    </li>)}
  </ol>;
}
