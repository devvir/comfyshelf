// A quiet, link-like button (cyan text, no fill): secondary actions beside a field or in a toolbar.
import { Button, type ButtonProps } from '@mantine/core';

export function GhostButton(p: ButtonProps & Omit<React.ComponentPropsWithoutRef<'button'>, keyof ButtonProps>) {
  return <Button variant="subtle" color="sky" c={p.disabled ? 'dimmed' : 'sky.4'} size="compact-sm" {...p} />;
}
