import { createTheme } from '@mui/material/styles';
import type { Band } from './api/types';

// Paytm theme (IMPLEMENTATION_PLAN §8.2). Swap hex values here if a Paytm brand kit arrives.
export const SKY = '#00BAF2';
export const NAVY = '#002E6E';
export const GREY = '#98A2B3';
export const BORDER = '#E4E9F2';
export const BAND_COLOR: Record<Band, 'success' | 'warning' | 'error'> = {
  Low: 'success', Medium: 'warning', High: 'error',
};

export const theme = createTheme({
  palette: {
    primary: { main: SKY, contrastText: '#FFFFFF' },
    secondary: { main: NAVY },
    background: { default: '#F5F7FA', paper: '#FFFFFF' },
    text: { primary: NAVY, secondary: '#5A6B85' },
    success: { main: '#12B76A' },
    warning: { main: '#F79009' },
    error: { main: '#F04438' },
    divider: BORDER,
  },
  shape: { borderRadius: 12 },
  typography: {
    fontFamily: 'Inter, system-ui, sans-serif',
    fontSize: 14,
    h4: { fontWeight: 700 },
    h5: { fontWeight: 700 },
    h6: { fontWeight: 600 },
    subtitle2: { fontWeight: 600 },
    button: { textTransform: 'none', fontWeight: 600 },
  },
  components: {
    MuiCssBaseline: { styleOverrides: { body: { fontVariantNumeric: 'tabular-nums' } } },
    MuiCard: {
      defaultProps: { elevation: 0 },
      styleOverrides: { root: { border: `1px solid ${BORDER}`, boxShadow: '0 1px 3px rgba(16,24,40,0.06)' } },
    },
    MuiChip: { styleOverrides: { root: { fontWeight: 600 } } },
  },
});
