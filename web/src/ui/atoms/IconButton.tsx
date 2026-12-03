// An icon-only button: always named (for screen readers) and with its name as a tooltip, plus the keys
// that do the same, if any ("Previous (←)").
import { forwardRef } from 'react';
import { ActionIcon, Tooltip } from '@mantine/core';
import { Icon, type IconName } from './Icon';

export interface IconButtonProps extends Omit<React.ComponentPropsWithoutRef<'button'>, 'children'> {
  icon: IconName | React.ReactNode;  // a name from Icon, or what to show (▸, ▾)
  label: string;                     // what it does
  keys?: string;                     // its shortcut, shown in the tooltip
  tip?: string | false;              // a longer tooltip than the label; false: none
  tone?: 'default' | 'subtle';       // framed (beside fields, pagers) or plain (in a toolbar, a row)
  size?: number | 'sm' | 'md';
  iconSize?: number;
  disabled?: boolean;
}

export const IconButton = forwardRef<HTMLButtonElement, IconButtonProps>(function IconButton(
  { icon, label, keys, tip, tone = 'subtle', size, iconSize, ...rest }, ref) {
  const glyph = typeof icon === 'string' && !/^[^a-z]/.test(icon) ? <Icon name={icon as IconName} size={iconSize} /> : icon;
  const btn = <ActionIcon ref={ref} variant={tone} color={tone === 'subtle' ? 'gray' : undefined} size={size} aria-label={label} {...rest}>{glyph}</ActionIcon>;
  return tip === false ? btn : <Tooltip label={(tip || label) + (keys ? ` (${keys})` : '')}>{btn}</Tooltip>;
});
