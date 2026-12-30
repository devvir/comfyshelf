// The app's icons (Tabler), by name, so every place uses the same one for the same thing.
import {
  IconAdjustmentsHorizontal, IconArrowNarrowDown, IconArrowNarrowUp, IconArrowsShuffle, IconBell, IconClock, IconDots, IconFrame, IconGripVertical, IconZoomCheck, IconLayoutAlignTop, IconPalette, IconPlayerSkipForward, IconSitemap, IconTrash, IconMap, IconLink, IconLinkOff, IconHandStop, IconMaximize, IconPointer, IconArrowBackUp, IconArrowForwardUp, IconChevronLeft, IconChevronRight, IconCopy, IconFolderOpen, IconFolderShare,
  IconCompass, IconDownload, IconFilter, IconFolders, IconHome, IconListDetails, IconLock, IconMinus, IconPhoto, IconPin, IconPinnedFilled, IconSquareCheck, IconTool, IconUsers, IconVectorBezier2, IconPlayerPause, IconPlayerPlay, IconPlayerStop, IconPlugConnected, IconPlus, IconRefresh, IconTerminal2, IconWand, IconSparkles, IconX, type IconProps,
  IconLayoutSidebarRight, IconArrowBarToUp, IconExternalLink, IconReplace, IconHelp, IconMovie, IconUserCircle, IconCpu, IconAlertTriangle, IconPuzzle, IconMasksTheater,
  IconPencil, IconEye, IconEyeOff,
} from '@tabler/icons-react';

const ICONS = {
  eye: IconEye, 'eye-off': IconEyeOff, edit: IconPencil, top: IconArrowBarToUp, chip: IconCpu, warn: IconAlertTriangle,
  scan: IconRefresh, move: IconFolderShare, log: IconTerminal2, settings: IconAdjustmentsHorizontal, close: IconX,
  prev: IconChevronLeft, next: IconChevronRight, copy: IconCopy, all: IconArrowBackUp, open: IconFolderOpen,
  plus: IconPlus, minus: IconMinus, pause: IconPlayerPause, play: IconPlayerPlay, stop: IconPlayerStop, comfy: IconPlugConnected, library: IconFolders, gallery: IconPhoto,
  enhance: IconWand, auto: IconSparkles, inspect: IconZoomCheck, undo: IconArrowBackUp, redo: IconArrowForwardUp, lock: IconLock, pin: IconPin, pinned: IconPinnedFilled,
  home: IconHome, canvas: IconVectorBezier2, queue: IconListDetails, tools: IconTool, filter: IconFilter, select: IconSquareCheck, users: IconUsers, explore: IconCompass, download: IconDownload, shuffle: IconArrowsShuffle,
  trash: IconTrash, palette: IconPalette, frame: IconFrame, align: IconLayoutAlignTop, bypass: IconPlayerSkipForward, subgraph: IconSitemap, more: IconDots, grip: IconGripVertical,
  up: IconArrowNarrowUp, down: IconArrowNarrowDown, map: IconMap, link: IconLink, linkOff: IconLinkOff, hand: IconHandStop, pointer: IconPointer, bell: IconBell, fullscreen: IconMaximize, queued: IconClock, details: IconLayoutSidebarRight, external: IconExternalLink, override: IconReplace, help: IconHelp, video: IconMovie, account: IconUserCircle, extension: IconPuzzle, theater: IconMasksTheater,
};
export type IconName = keyof typeof ICONS;
export function Icon({ name, ...p }: { name: IconName } & IconProps) {
  const C = ICONS[name] ?? ICONS.more;  // a name this build does not draw (a page added by a newer server): a plain mark, not a crash
  return <C size={18} stroke={1.8} {...p} />;
}
