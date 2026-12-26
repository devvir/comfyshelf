/** The editor's icons: plain strokes on a 24-unit grid, in the text colour. */
const PATHS: Record<string, string> = {
  play: 'M7 5l12 7-12 7z',
  pause: 'M7 5h3v14H7zM14 5h3v14h-3z',
  first: 'M6 5v14M18 5L9 12l9 7z',
  last: 'M18 5v14M6 5l9 7-9 7z',
  back: 'M15 6l-6 6 6 6',
  forward: 'M9 6l6 6-6 6',
  undo: 'M9 14L4 9l5-5M4 9h11a5 5 0 010 10h-4',
  redo: 'M15 14l5-5-5-5M20 9H9a5 5 0 000 10h4',
  split: 'M12 3v18M5 8l4 4-4 4M19 8l-4 4 4 4',
  trash: 'M5 7h14M10 11v6M14 11v6M7 7l1 13h8l1-13M9 7V4h6v3',
  plus: 'M12 5v14M5 12h14',
  zoomIn: 'M10 4a6 6 0 100 12 6 6 0 000-12zM20 20l-5.5-5.5M10 7v6M7 10h6',
  zoomOut: 'M10 4a6 6 0 100 12 6 6 0 000-12zM20 20l-5.5-5.5M7 10h6',
  fit: 'M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5',
  export: 'M12 15V3M7 8l5-5 5 5M5 14v6h14v-6',
  eye: 'M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM12 9a3 3 0 100 6 3 3 0 000-6z',
  eyeOff: 'M3 3l18 18M10.6 6.1A9 9 0 0112 6c6 0 10 6 10 6a15 15 0 01-3 3.6M6.6 6.6C3.6 8.4 2 12 2 12s4 6 10 6a9 9 0 004-1',
  sound: 'M4 9h4l5-4v14l-5-4H4zM17 9a4 4 0 010 6',
  mute: 'M4 9h4l5-4v14l-5-4H4zM17 9l4 6M21 9l-4 6',
  close: 'M6 6l12 12M18 6L6 18',
  list: 'M4 6h16M4 12h16M4 18h16',
  magnet: 'M6 4v8a6 6 0 0012 0V4M6 8h4M14 8h4',
  ripple: 'M3 12h4l2-4 2 8 2-4h8',
  join: 'M4 12h16M8 8l-4 4 4 4M16 8l4 4-4 4',
  transition: 'M4 18L20 6M4 6h7M13 18h7',
  freeze: 'M12 2v20M3.3 7l17.4 10M3.3 17l17.4-10M9 4l3 2 3-2M9 20l3-2 3 2',
  camera: 'M4 8h3l2-3h6l2 3h3v11H4zM12 10a3.5 3.5 0 100 7 3.5 3.5 0 000-7z',
  more: 'M5 12h.01M12 12h.01M19 12h.01',
  copy: 'M9 9h11v11H9zM5 15H4V4h11v1',
  paste: 'M9 4h6v3H9zM9 5H6v15h12V5h-3M9 12h6M9 16h4',
  prevCut: 'M5 5v14M19 6l-6 6 6 6',
  nextCut: 'M19 5v14M5 6l6 6-6 6',
  scissors: 'M6 7a2 2 0 100-.1M6 17a2 2 0 100-.1M8 8l12 9M8 16l12-9',
};

export type IconName = keyof typeof PATHS;

export function Icon({ name, size = 18 }: { name: IconName; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={PATHS[name]} fill={name === 'play' || name === 'first' || name === 'last' ? 'currentColor' : 'none'} />
    </svg>
  );
}
