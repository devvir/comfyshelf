// The look: a cool near-black, amber for actions and the brand, cyan for focus and information.
import { createTheme, type CSSVariablesResolver, type MantineColorsTuple } from '@mantine/core';

const amber: MantineColorsTuple = ['#fff8e1', '#ffefc0', '#ffe194', '#ffd166', '#ffc24a', '#ffb224', '#f59f0b', '#d98400', '#b06b00', '#8a5300'];
const sky: MantineColorsTuple = ['#e5f7ff', '#c2ecff', '#97dfff', '#6cd2ff', '#5ccbff', '#38b8f2', '#1d9bd6', '#147cb0', '#0e5f88', '#094463'];
const dark: MantineColorsTuple = ['#e8ebf1', '#c3c8d2', '#9aa2b1', '#7d8698', '#4a5261', '#2c323c', '#1e232c', '#161a21', '#0f1216', '#0a0c0f'];

const FLOATING_Z = 1000;  // above any window (a window opened over another rises by one each)

export const theme = createTheme({
  primaryColor: 'amber',
  primaryShade: { light: 6, dark: 5 },
  colors: { amber, sky, dark },
  defaultRadius: 'md',
  fontFamily: 'system-ui, -apple-system, "Segoe UI", sans-serif',
  fontFamilyMonospace: 'ui-monospace, "JetBrains Mono", Menlo, monospace',
  cursorType: 'pointer',
  focusRing: 'auto',
  components: {
    Button: { defaultProps: { variant: 'default' } },
    // lists, menus and tips open over every window, also one opened over another (ui/organisms/Dialog: 200, 400 and up)
    Tooltip: { defaultProps: { openDelay: 400, withArrow: true, zIndex: FLOATING_Z } },
    Modal: { defaultProps: { centered: true, overlayProps: { backgroundOpacity: 0.55, blur: 6 }, radius: 'lg' } },
    Menu: { defaultProps: { radius: 'md', shadow: 'xl', zIndex: FLOATING_Z } },
    Popover: { defaultProps: { radius: 'md', shadow: 'xl', zIndex: FLOATING_Z } },
    Combobox: { defaultProps: { zIndex: FLOATING_Z } },
  },
});

export const cssVariables: CSSVariablesResolver = () => ({
  variables: {
    '--cs-gloss': 'linear-gradient(180deg, rgba(255,255,255,.045), rgba(255,255,255,0) 55%)',
    '--cs-hi': 'inset 0 1px 0 rgba(255,255,255,.06)',
    '--cs-shadow': '0 10px 30px rgba(0,0,0,.45)',
    '--cs-mono': 'ui-monospace, "JetBrains Mono", Menlo, monospace',
    '--cs-status': '28px',  // the status bar's height: what floats at the bottom of the page stays above it
  },
  light: {},
  dark: {
    '--mantine-color-body': '#0e1014',
    '--cs-panel': '#151920',
    '--cs-panel2': '#1d222b',
    '--cs-line': '#2a3039',
    '--cs-ink': '#e8ebf1',
    '--cs-muted': '#8d95a4',
    '--cs-hash': '#8c93a0',
    '--cs-acc': '#ffb224',
    '--cs-acc2': '#5ccbff',
    '--cs-bad': '#ff6b5a',
    '--cs-ok': '#5fd68a',
  },
});
