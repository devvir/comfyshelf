// An icon-only button: always named (for screen readers) and with its name as a tooltip, plus the keys
// that do the same, if any ("Previous (←)"). An action that takes a moment (onClick returns a promise) shows a
// spinner until it is over (useBusyPress, as Button).
import { forwardRef } from 'react';
import { ActionIcon, Tooltip } from '@mantine/core';
import { Icon, type IconName } from './Icon';
import { useKeysOf } from '../../lib/shortcuts';
import { useBusyPress } from './pending';

export interface IconButtonProps extends Omit<React.ComponentPropsWithoutRef<'button'>, 'children' | 'onClick'> {
  onClick?: (e: React.MouseEvent<HTMLButtonElement>) => unknown;
  icon: IconName | React.ReactNode;  // a name from Icon, or what to show (▸, ▾)
  label: string;                     // what it does
  keys?: string;                     // what else does it (Ctrl+wheel), shown in the tooltip
  command?: string;                  // the command it is (lib/shortcuts.ts): its keys, as the user has them, are shown instead
  tip?: string | false;              // a longer tooltip than the label; false: none
  tone?: 'default' | 'subtle';       // framed (beside fields, pagers) or plain (in a toolbar, a row)
  size?: number | 'sm' | 'md';
  iconSize?: number;
  disabled?: boolean;
  href?: string;                     // a link instead of a button: it opens in a new tab
}

export const IconButton = forwardRef<HTMLButtonElement, IconButtonProps>(function IconButton(
  { icon, label, keys: fixed, command, tip, tone = 'subtle', size, iconSize, href, onClick, ...rest }, ref) {
  const { busy, press } = useBusyPress(onClick), keys = useKeysOf()(command) ?? fixed;
  const glyph = typeof icon === 'string' && !/^[^a-z]/.test(icon) ? <Icon name={icon as IconName} size={iconSize} /> : icon;
  const look = { variant: tone, color: tone === 'subtle' ? 'gray' : undefined, size, 'aria-label': label };
  const btn = href != null
    ? <ActionIcon component="a" href={href} target="_blank" rel="noopener" {...look} {...rest as React.ComponentPropsWithoutRef<'a'>}
        ref={ref as unknown as React.Ref<HTMLAnchorElement>} onClick={onClick as unknown as React.MouseEventHandler<HTMLAnchorElement>}>{glyph}</ActionIcon>
    : <ActionIcon ref={ref} {...look} {...rest} onClick={press} loading={busy}>{glyph}</ActionIcon>;
  return tip === false ? btn : <Tooltip label={(tip || label) + (keys ? ` (${keys})` : '')}>{btn}</Tooltip>;
});
