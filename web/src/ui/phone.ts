// A phone: a narrow screen (under 48em), or a touch screen that is short (a phone held sideways). The templates
// lay out for it; the pages drop what has no room there. The CSS modules repeat this query: change both.
import { useMediaQuery } from '@mantine/hooks';

export const PHONE = '(max-width: 48em), (pointer: coarse) and (max-height: 32em)';
/** A phone held sideways: little height, so what is stacked upright goes side by side. The CSS modules repeat this one too. */
export const SIDEWAYS = '(pointer: coarse) and (max-height: 32em) and (min-width: 35em)';
export const useSideways = () => !!useMediaQuery(SIDEWAYS);
export const usePhone = () => !!useMediaQuery(PHONE);
export const isPhone = () => window.matchMedia(PHONE).matches;

/** A touch screen: no Ctrl or Shift to add to a choice, so a tap adds (and a tap on what is picked removes it). */
export const TOUCH = '(hover: none) and (pointer: coarse)';
export const isTouch = () => window.matchMedia(TOUCH).matches;
