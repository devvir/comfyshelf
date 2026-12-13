// A phone: Select mode. With it on, a tap picks (what Ctrl+click does with a mouse), in the gallery and in the queue
// alike. Leaving it drops what was picked there.
import { useSession } from '../../store/session';
import { Button, Icon } from '../../ui';

export function SelectMode({ hint, onLeave }: { hint: string; onLeave: () => void }) {
  const on = useSession(x => x.selecting);
  return <Button size="compact-sm" tone={on ? 'primary' : undefined} aria-pressed={on} leftSection={<Icon name="select" size={14} />} title={hint}
    onClick={() => { useSession.getState().set({ selecting: !on }); if (on) onLeave(); }}>Select</Button>;
}
