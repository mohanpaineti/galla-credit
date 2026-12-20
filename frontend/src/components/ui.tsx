import type { ReactNode } from 'react';
import { Card, CardContent, Chip, Typography } from '@mui/material';
import CheckCircleOutline from '@mui/icons-material/CheckCircleOutlineOutlined';
import WarningAmber from '@mui/icons-material/WarningAmber';
import ErrorOutline from '@mui/icons-material/ErrorOutlineOutlined';
import type { Band, Decision, Signal } from '../api/types';
import { BAND_COLOR } from '../theme';

const money = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 });
export const inr = (n: number) => money.format(n);

export const SIGNAL_LABEL: Record<Signal, string> = {
  none: 'No signal',
  seasonal: 'Expected seasonal dip',
  decline: 'Income decline',
  channel_shift: 'Channel shift (unverified)',
  resolved_aa: 'Resolved by bank data',
};
const SIGNAL_COLOR: Record<Signal, 'default' | 'info' | 'error' | 'warning' | 'success'> = {
  none: 'default', seasonal: 'info', decline: 'error', channel_shift: 'warning', resolved_aa: 'success',
};
const BAND_ICON = { Low: <CheckCircleOutline />, Medium: <WarningAmber />, High: <ErrorOutline /> };

// Band is never colour-only: word + icon (§8.2).
export const BandChip = ({ band, size = 'small' }: { band: Band; size?: 'small' | 'medium' }) => (
  <Chip size={size} color={BAND_COLOR[band]} icon={BAND_ICON[band]} label={band} />
);
export const SignalChip = ({ signal }: { signal: Signal }) => (
  <Chip size="small" variant="outlined" color={SIGNAL_COLOR[signal]} label={SIGNAL_LABEL[signal]} />
);

const DECISION: Record<Decision, ['success' | 'warning' | 'error', string]> = {
  approve: ['success', 'Approve'], reduce: ['warning', 'Reduce'], decline: ['error', 'Decline'],
};
export const DecisionChip = ({ d }: { d: Decision }) => <Chip size="small" color={DECISION[d][0]} label={DECISION[d][1]} />;

export const Kpi = ({ label, value, hint }: { label: string; value: ReactNode; hint?: string }) => (
  <Card sx={{ height: '100%' }}>
    <CardContent>
      <Typography variant="body2" color="text.secondary">{label}</Typography>
      <Typography component="div" sx={{ fontSize: 28, fontWeight: 700, color: 'secondary.main', lineHeight: 1.3 }}>{value}</Typography>
      {hint && <Typography variant="caption" color="text.secondary">{hint}</Typography>}
    </CardContent>
  </Card>
);

export const Section = ({ title, action, children }: { title: string; action?: ReactNode; children: ReactNode }) => (
  <Card sx={{ height: '100%' }}>
    <CardContent>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8, marginBottom: 8 }}>
        <Typography variant="h6">{title}</Typography>
        {action}
      </div>
      {children}
    </CardContent>
  </Card>
);
