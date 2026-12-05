// A phone: a narrow screen (under 48em). The templates lay out for it; the pages drop what has no room there.
import { useMediaQuery } from '@mantine/hooks';

export const PHONE = '(max-width: 48em)';
export const usePhone = () => !!useMediaQuery(PHONE);
export const isPhone = () => window.matchMedia(PHONE).matches;
