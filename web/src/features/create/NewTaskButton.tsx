// The + beside the name in the top bar: a new image or video, from words or from a file (CreateWindow).
import { useSession } from '../../store/session';
import { Button, Icon } from '../../ui';
import { useLookOnly } from '../access/AccessGate';

export function NewTaskButton() {
  const look = useLookOnly();
  if (look) return null;  // a space only looked at: nothing is made in it
  return <Button tone="primary" size="compact-sm" px={6} aria-label="New task" title="New task" onClick={() => useSession.getState().set({ creating: true })}>
    <Icon name="plus" size={16} /></Button>;
}
