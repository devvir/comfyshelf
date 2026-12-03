// The app's icons (Tabler), by name, so every place uses the same one for the same thing.
import {
  IconAdjustmentsHorizontal, IconArrowBackUp, IconChevronLeft, IconChevronRight, IconCopy, IconFolderOpen, IconFolderShare,
  IconMinus, IconPlayerPause, IconPlus, IconRefresh, IconTerminal2, IconX, type IconProps,
} from '@tabler/icons-react';

const ICONS = {
  scan: IconRefresh, move: IconFolderShare, log: IconTerminal2, settings: IconAdjustmentsHorizontal, close: IconX,
  prev: IconChevronLeft, next: IconChevronRight, copy: IconCopy, all: IconArrowBackUp, open: IconFolderOpen,
  plus: IconPlus, minus: IconMinus, paused: IconPlayerPause,
};
export type IconName = keyof typeof ICONS;
export function Icon({ name, ...p }: { name: IconName } & IconProps) {
  const C = ICONS[name];
  return <C size={18} stroke={1.8} {...p} />;
}
