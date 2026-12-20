import { useEffect, useState } from 'react';
import {
  Alert, Box, Button, Card, CardContent, Chip, CircularProgress, Dialog, DialogActions, DialogContent, DialogTitle, Grid, IconButton, Slider, Snackbar, Stack, Switch,
  Table, TableBody, TableCell, TableHead, TableRow, ToggleButton, ToggleButtonGroup, Typography,
} from '@mui/material';
import PlayArrow from '@mui/icons-material/PlayArrow';
import Pause from '@mui/icons-material/Pause';
import Timeline from '@mui/lab/Timeline';
import TimelineItem from '@mui/lab/TimelineItem';
import TimelineSeparator from '@mui/lab/TimelineSeparator';
import TimelineConnector from '@mui/lab/TimelineConnector';
import TimelineContent from '@mui/lab/TimelineContent';
import TimelineDot from '@mui/lab/TimelineDot';
import { LineChart } from '@mui/x-charts/LineChart';
import { BarChart } from '@mui/x-charts/BarChart';
import { ChartsReferenceLine } from '@mui/x-charts/ChartsReferenceLine';
import type { AlertEvent, LedgerDay, MerchantBundle, Scenario } from '../api/types';
import { getMerchant, postAaConsent, postDecision, simulateShock } from '../api/client';
import { BandChip, DecisionChip, Kpi, Section, SignalChip, inr } from '../components/ui';
import { GREY, NAVY, SKY, BORDER } from '../theme';

const LAST_DAY = 364;
const SCENARIOS: [Scenario, string][] = [['base', 'Base'], ['seasonal', 'A · Seasonal dip'], ['decline', 'B · Genuine decline'], ['switch', 'C · QR switch']];
const kRs = (v: number) => (Math.abs(v) >= 1000 ? `₹${+(v / 1000).toFixed(1)}k` : `₹${v}`);
const money = (v: number | null) => (v == null ? '' : inr(v));
const dayOf = (origin: string, date: string) => Math.round((Date.parse(date) - Date.parse(origin)) / 864e5);
const noMark = { showMark: false } as const;
const xDays = (ts: number[]) => [{ data: ts, min: 0, max: LAST_DAY, label: 'Loan day' }];

export default function Merchant({ id }: { id: string }) {
  const [scenario, setScenario] = useState<Scenario>('base');
  const [b, setB] = useState<MerchantBundle | null>(null);
  const [day, setDay] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [galla, setGalla] = useState(true);
  const [toast, setToast] = useState('');
  const [missing, setMissing] = useState(false);
  const [custom, setCustom] = useState(false);       // a live custom-shock bundle is on screen
  const [reload, setReload] = useState(0);           // lets re-picking the same scenario refetch after a custom run
  const [shockOpen, setShockOpen] = useState(false);

  useEffect(() => {
    setMissing(false);
    getMerchant(id, scenario).then(setB).catch(() => { setB(null); setMissing(true); });
  }, [id, scenario, reload]);
  const pick = (s: Scenario) => { setCustom(false); setScenario(s); setReload((n) => n + 1); };
  const running = playing && day < LAST_DAY;
  useEffect(() => {
    if (!running) return;
    const h = setInterval(() => setDay((d) => Math.min(d + 1, LAST_DAY)), 50);
    return () => clearInterval(h);
  }, [running]);

  if (missing) return <Alert severity="warning">No detail data for merchant {id}. Re-run <code>export.py</code> to include it.</Alert>;
  if (!b) return null;
  const c = b.contract;
  const policy = galla ? 'flex' : 'fixed';
  const L = b.ledger[policy][day];
  const r = b.risk[day];
  const decide = (a: 'approve' | 'reject' | 'review') =>
    postDecision(b.merchant.id, a).then(() => setToast(`Decision recorded: ${a}`));
  const askAa = () => postAaConsent(b.merchant.id).then((nb) => { setB(nb); setToast('Bank-data consent received (AA)'); });
  const runShock = (p: Shock) => simulateShock(b.merchant.id, p)
    .then((nb) => { setB(nb); setCustom(true); setDay(Math.min(p.startDay + 45, LAST_DAY)); setToast('Live result'); })
    .catch(() => {
      pick(p.paytmShareDropPct > p.dropPct ? 'switch' : p.dropPct >= 15 ? 'decline' : 'base');
      setToast('Live run unavailable — showing the nearest precomputed future');
    })
    .finally(() => setShockOpen(false));

  return (
    <>
      {/* Header: scenario, day scrubber, Today vs Galla */}
      <Card sx={{ position: 'sticky', top: 72, zIndex: 3, mb: 2 }}>
        <CardContent sx={{ py: '12px !important' }}>
          <Stack direction="row" useFlexGap sx={{ flexWrap: 'wrap', alignItems: 'center', gap: 2 }}>
            <Box sx={{ minWidth: 220 }}>
              <Typography variant="h5">{b.merchant.name}</Typography>
              <Typography variant="body2" color="text.secondary">
                {b.merchant.city} · {b.merchant.storeType}{id === 'M0000' && ` · ${b.scenarioLabel}`}
              </Typography>
            </Box>
            {id === 'M0000' && (   // scripted futures exist only for the demo merchant
              <ToggleButtonGroup size="small" exclusive color="primary" value={custom ? null : scenario}
                onChange={(_, v: Scenario | null) => v && pick(v)}>
                {SCENARIOS.map(([k, l]) => <ToggleButton key={k} value={k}>{l}</ToggleButton>)}
              </ToggleButtonGroup>
            )}
            {custom && <Chip color="primary" label="Custom" />}
            {id === 'M0000' && <Button size="small" variant="outlined" onClick={() => setShockOpen(true)}>Custom shock (live)</Button>}
            <Box sx={{ flex: 1 }} />
            <Stack direction="row" sx={{ alignItems: 'center' }}>
              <Typography sx={{ fontWeight: galla ? 400 : 700 }}>Today (fixed EDI)</Typography>
              <Switch checked={galla} onChange={(e) => setGalla(e.target.checked)} slotProps={{ input: { 'aria-label': 'Today vs Galla' } }} />
              <Typography sx={{ fontWeight: galla ? 700 : 400 }}>Galla Credit (flex)</Typography>
            </Stack>
          </Stack>
          <Stack direction="row" spacing={2} sx={{ alignItems: 'center', mt: 0.5 }}>
            <IconButton color="primary" aria-label={running ? 'Pause' : 'Play'}
              onClick={() => { if (!running && day >= LAST_DAY) setDay(0); setPlaying(!running); }}>
              {running ? <Pause /> : <PlayArrow />}
            </IconButton>
            <Slider sx={{ flex: 1 }} value={day} min={0} max={LAST_DAY} onChange={(_, v) => setDay(v as number)} aria-label="Loan day"
              marks={b.shockDay != null ? [{ value: b.shockDay, label: 'Shock' }] : []} />
            <Typography sx={{ minWidth: 170, fontWeight: 600 }}>Day {day} · {L.date}</Typography>
          </Stack>
        </CardContent>
      </Card>

      <Grid container spacing={2}>
        {/* 1. Overview */}
        <Grid size={{ xs: 6, md: 3 }}><Kpi label="Loan limit" value={inr(b.limit.limit)} hint={`requested ${inr(b.limit.requested)}`} /></Grid>
        <Grid size={{ xs: 6, md: 3 }}><Kpi label="Daily EDI (reference)" value={inr(Math.round(c.edi))} hint={`floor ${inr(c.floor)} · cap ${inr(c.cap)}`} /></Grid>
        <Grid size={{ xs: 6, md: 3 }}><Kpi label={`Due on day ${day} (${policy})`} value={inr(L.due)} hint={`Paytm settlement ${inr(L.qr)}`} /></Grid>
        <Grid size={{ xs: 6, md: 3 }}><Kpi label="Risk band (Galla)" value={<BandChip band={r.band} size="medium" />} hint={`score ${r.score} / 100`} /></Grid>

        <Grid size={{ xs: 12, md: 6 }}>
          <Section title="Limit decision" action={<DecisionChip d={b.limit.decision} />}>
            <Stack direction="row" spacing={3} sx={{ mb: 1.5 }}>
              <Amount label="Requested" v={b.limit.requested} />
              <Amount label="Galla limit" v={b.limit.limit} strong />
              <Amount label="Today's rule" v={b.limit.todayLimit} />
            </Stack>
            {b.limit.binding && <Typography variant="body2" sx={{ mb: 1 }}><b>Limited by:</b> {b.limit.binding}</Typography>}
            <Table size="small">
              <TableBody>
                {Object.entries(b.limit.caps).map(([k, v]) => (
                  <TableRow key={k} selected={k === b.limit.binding}>
                    <TableCell>{k}</TableCell><TableCell align="right">{inr(v)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
            <Alert severity="info" icon={false} sx={{ my: 1.5 }}>{b.limit.merchantMessage}</Alert>
            <Stack direction="row" spacing={1}>
              <Button variant="contained" onClick={() => decide('approve')}>Approve</Button>
              <Button variant="outlined" color="error" onClick={() => decide('reject')}>Reject</Button>
              <Button variant="outlined" color="secondary" onClick={() => decide('review')}>Review</Button>
            </Stack>
          </Section>
        </Grid>
        <Grid size={{ xs: 12, md: 6 }}>
          <Section title="Key fact statement">
            <Box sx={{ bgcolor: '#E6F8FE', borderRadius: 2, p: 2, mb: 1.5 }}>
              <Typography variant="body2" color="text.secondary">Total repayable</Typography>
              <Typography sx={{ fontSize: 32, fontWeight: 700 }}>{inr(c.total)}</Typography>
              <Typography variant="body2"><b>Same for fixed and flexible</b> — flex changes when you pay, not how much.</Typography>
            </Box>
            <Table size="small">
              <TableBody>
                {([
                  ['Principal', inr(c.principal)],
                  ['Tenure', `${c.tenureDays} days from ${c.originDate}`],
                  ['Daily EDI (fixed)', inr(Math.round(c.edi))],
                  ['Flexible daily due', `${inr(c.floor)} floor – ${inr(c.cap)} cap`],
                  ['Max deferral at any time', inr(c.kRupees)],
                  ['Sweep cap', `${c.sweepCap * 100}% of a day's Paytm settlement; rest by AutoPay`],
                  ['APR incl. fee', `${(c.aprInclFee * 100).toFixed(1)}%`],
                  ['Unpaid at maturity', 'Overdue — no extension, no balloon'],
                ] as const).map(([k, v]) => (
                  <TableRow key={k}><TableCell>{k}</TableCell><TableCell align="right">{v}</TableCell></TableRow>
                ))}
              </TableBody>
            </Table>
          </Section>
        </Grid>

        {/* 2. Forecast fan */}
        <Grid size={12}><Forecast b={b} day={day} /></Grid>

        {/* 3. Repayment */}
        <Grid size={{ xs: 12, lg: 7 }}><Repayment b={b} day={day} galla={galla} /></Grid>

        {/* 4. Risk */}
        <Grid size={{ xs: 12, lg: 5 }}>
          <Section title="Risk monitoring" action={galla && <BandChip band={r.band} />}>
            {galla ? (
              <>
                <LineChart height={200} skipAnimation hideLegend margin={{ left: 0, right: 8 }}
                  xAxis={xDays(b.risk.slice(0, day + 1).map((d) => d.t))} yAxis={[{ min: 0, max: 100, width: 32 }]}
                  series={[{ data: b.risk.slice(0, day + 1).map((d) => d.score), label: 'Risk score', color: NAVY, ...noMark }]}>
                  <ChartsReferenceLine y={40} label="Medium" lineStyle={{ stroke: '#F79009', strokeDasharray: '4 4' }} labelAlign="end" />
                  <ChartsReferenceLine y={70} label="High" lineStyle={{ stroke: '#F04438', strokeDasharray: '4 4' }} labelAlign="end" />
                </LineChart>
                <Stack direction="row" spacing={1} sx={{ my: 1 }}><SignalChip signal={r.signal} /></Stack>
                <Box component="ol" sx={{ pl: 2.5, my: 0 }}>
                  {r.reasons.slice(0, 3).map((x) => <li key={x}><Typography variant="body2">{x}</Typography></li>)}
                </Box>
              </>
            ) : (
              <Alert severity="warning">Today's process has no early-warning score: the lender learns about stress at the first missed instalment.</Alert>
            )}
            {b.scenario === 'switch' && (
              <Button variant="contained" sx={{ mt: 1.5 }} onClick={askAa}>Ask for bank-data consent (AA)</Button>
            )}
            <LeadTime b={b} day={day} />
            <Stack direction="row" spacing={1} sx={{ mt: 1 }}>
              <Events title="Today (fixed EDI)" events={b.alerts.today} day={day} active={!galla} />
              <Events title="Galla Credit" events={b.alerts.galla} day={day} active={galla} />
            </Stack>
          </Section>
        </Grid>

        {/* 5. Total income after AA consent */}
        {b.aa && (
          <Grid size={12}>
            <Section title="Total income from bank data (AA)" action={<Chip color="success" label="Total income stable · Paytm share fell" />}>
              <LineChart height={240} skipAnimation margin={{ left: 0, right: 8 }}
                xAxis={xDays(b.aa.slice(0, day + 1).map((_, i) => i))} yAxis={[{ width: 48, valueFormatter: kRs }]}
                series={[
                  { data: b.aa.slice(0, day + 1).map((d) => d.aaCredits), label: 'Bank credits (all channels)', color: NAVY, valueFormatter: money, ...noMark },
                  { data: b.aa.slice(0, day + 1).map((d) => d.paytmQr), label: 'Paytm QR', color: SKY, valueFormatter: money, ...noMark },
                ]} />
            </Section>
          </Grid>
        )}

        {/* 6. What the merchant sees (P1) */}
        <Grid size={{ xs: 12, lg: 5 }}><MerchantPhone b={b} day={day} onConsent={askAa} /></Grid>
      </Grid>
      <ShockDialog open={shockOpen} onClose={() => setShockOpen(false)} onRun={runShock} />
      <Snackbar open={!!toast} autoHideDuration={2500} onClose={() => setToast('')} message={toast} />
    </>
  );
}

const Amount = ({ label, v, strong }: { label: string; v: number; strong?: boolean }) => (
  <Box>
    <Typography variant="caption" color="text.secondary">{label}</Typography>
    <Typography sx={{ fontSize: strong ? 24 : 18, fontWeight: 700, color: strong ? 'primary.main' : 'secondary.main' }}>{inr(v)}</Typography>
  </Box>
);

function Forecast({ b, day }: { b: MerchantBundle; day: number }) {
  const n = b.history.length;
  const x = [...b.history.map((h) => new Date(h.date)), ...b.forecast.map((f) => new Date(f.date))];
  const pad = Array<null>(n).fill(null);
  const fc = (fn: (f: MerchantBundle['forecast'][number]) => number) => [...pad, ...b.forecast.map(fn)];
  // Actuals inside the forecast window appear as the day slider passes them.
  const actual = [...b.history.map((h) => h.qr), ...b.forecast.map((f, i) => (i <= day ? f.actual : null))];
  const band = (stack: string, color: string) => ({ area: true, stack, color, ...noMark, valueFormatter: () => null });
  const lo = new Date(x[0]).getTime(), hi = new Date(x[x.length - 1]).getTime();
  return (
    <Section title="Cash-flow forecast" action={<Chip size="small" variant="outlined" label="180 days history · 30-day P10–P90 fan" />}>
      <LineChart height={280} skipAnimation margin={{ left: 0, right: 8 }}
        xAxis={[{ data: x, scaleType: 'time', valueFormatter: (d: Date) => d.toLocaleDateString('en-IN', { day: 'numeric', month: 'short' }) }]}
        yAxis={[{ width: 48, valueFormatter: kRs }]}
        series={[
          // Fan = stacked areas: transparent base at P10, visible band P90−P10; inner band P40–P60.
          { ...band('outer', 'transparent'), data: fc((f) => f.p10) },
          { ...band('outer', 'rgba(0,186,242,0.15)'), data: fc((f) => f.p90 - f.p10), label: 'P10–P90' },
          { ...band('inner', 'transparent'), data: fc((f) => f.p40) },
          { ...band('inner', 'rgba(0,186,242,0.30)'), data: fc((f) => f.p60 - f.p40), label: 'P40–P60' },
          { data: fc((f) => f.p40), label: 'P40 (conservative)', color: SKY, ...noMark, valueFormatter: money },
          { data: fc((f) => f.p50), label: 'P50', color: '#0086B3', ...noMark, valueFormatter: money },
          { data: actual, label: 'Actual Paytm QR', color: NAVY, ...noMark, valueFormatter: money },
        ]}>
        <ChartsReferenceLine x={x[n]} label="Loan start" lineStyle={{ stroke: GREY, strokeDasharray: '3 3' }} />
        {b.festivals.filter((f) => { const t = Date.parse(f.date); return t >= lo && t <= hi; })
          .map((f) => <ChartsReferenceLine key={f.date} x={new Date(f.date)} label={f.name} lineStyle={{ stroke: '#F79009' }} />)}
      </LineChart>
    </Section>
  );
}

const sum = (xs: LedgerDay[], f: (d: LedgerDay) => number) => xs.reduce((s, d) => s + f(d), 0);

function Repayment({ b, day, galla }: { b: MerchantBundle; day: number; galla: boolean }) {
  const fixed = b.ledger.fixed.slice(0, day + 1), flex = b.ledger.flex.slice(0, day + 1);
  const ts = fixed.map((d) => d.t);
  const sel = galla ? flex : fixed;
  // Selected policy is bold; the other stays visible but faded, so the comparison is always on screen.
  const tone = (isFlex: boolean) => (isFlex === galla ? (isFlex ? NAVY : '#667085') : isFlex ? 'rgba(0,46,110,0.25)' : 'rgba(152,162,179,0.5)');
  const marks = (labels: boolean) => (
    <>
      {b.festivals.map((f) => {
        const t = dayOf(b.contract.originDate, f.date);
        return t >= 0 && t <= LAST_DAY ? (
          <ChartsReferenceLine key={f.date} x={t} label={labels ? f.name : undefined} labelAlign="start"
            labelStyle={{ fontSize: 10 }} lineStyle={{ stroke: '#F79009' }} />
        ) : null;
      })}
      {b.shockDay != null && (
        <ChartsReferenceLine x={b.shockDay} label={labels ? 'Shock' : undefined} labelAlign="start"
          labelStyle={{ fontSize: 10 }} lineStyle={{ stroke: '#F04438', strokeDasharray: '4 4' }} />
      )}
    </>
  );
  const stats: [string, (l: LedgerDay[]) => string][] = [
    ['Squeeze days (cash left too low)', (l) => String(l.filter((d) => d.squeeze).length)],
    ['Auto-debit bounces', (l) => String(l.filter((d) => d.bounce).length)],
    ['Max days past due', (l) => String(Math.max(...l.map((d) => d.dpd)))],
    ['Paid so far', (l) => inr(l[l.length - 1].paidCum)],
    ['Cash left today', (l) => inr(l[l.length - 1].cashLeft)],
    ['Total repayable (contract)', () => inr(b.contract.total)],
  ];
  return (
    <Section title="Repayment: today's fixed EDI vs Galla flex">
      <Typography variant="subtitle2">Daily due vs Paytm settlement</Typography>
      <LineChart height={210} skipAnimation margin={{ left: 0, right: 8 }} xAxis={xDays(ts)}
        yAxis={[{ width: 48, valueFormatter: kRs }]}
        series={[
          { data: fixed.map((d) => d.qr), label: 'Paytm settlement', color: 'rgba(0,186,242,0.45)', valueFormatter: money, ...noMark },
          { data: fixed.map((d) => d.due), label: 'Fixed EDI due', color: tone(false), valueFormatter: money, ...noMark },
          { data: flex.map((d) => d.due), label: 'Galla flex due', color: tone(true), valueFormatter: money, ...noMark },
        ]}>{marks(true)}</LineChart>
      <Typography variant="subtitle2">Merchant cash left after repayment (dots = squeeze days)</Typography>
      <LineChart height={190} skipAnimation margin={{ left: 0, right: 8 }} xAxis={xDays(ts)}
        yAxis={[{ width: 48, valueFormatter: kRs }]}
        series={[
          { data: fixed.map((d) => d.cashLeft), label: 'Fixed', color: tone(false), valueFormatter: money, showMark: ({ index }) => !galla && fixed[index].squeeze },
          { data: flex.map((d) => d.cashLeft), label: 'Galla flex', color: tone(true), valueFormatter: money, showMark: ({ index }) => galla && flex[index].squeeze },
        ]}>{marks(false)}</LineChart>
      <Typography variant="subtitle2">Repaid so far vs fixed-EDI reference path ({galla ? 'Galla flex' : 'fixed'})</Typography>
      <LineChart height={170} skipAnimation margin={{ left: 0, right: 8 }} xAxis={xDays(ts)}
        yAxis={[{ width: 48, min: 0, max: b.contract.total, valueFormatter: kRs }]}
        series={[
          { data: sel.map((d) => d.refPaidCum), label: 'Reference path', color: GREY, valueFormatter: money, ...noMark },
          { data: sel.map((d) => d.paidCum), label: 'Paid', color: galla ? NAVY : '#667085', valueFormatter: money, ...noMark },
        ]} />
      <Table size="small" sx={{ mt: 1 }}>
        <TableHead>
          <TableRow>
            <TableCell>Up to day {day}</TableCell>
            <TableCell align="right" sx={{ fontWeight: galla ? 400 : 700 }}>Today (fixed)</TableCell>
            <TableCell align="right" sx={{ fontWeight: galla ? 700 : 400 }}>Galla flex</TableCell>
          </TableRow>
        </TableHead>
        <TableBody>
          {stats.map(([k, f]) => (
            <TableRow key={k}><TableCell>{k}</TableCell><TableCell align="right">{f(fixed)}</TableCell><TableCell align="right">{f(flex)}</TableCell></TableRow>
          ))}
          <TableRow>
            <TableCell>Collected incl. post-maturity (455 days)</TableCell>
            <TableCell align="right">{inr(sum(b.ledger.fixed, (d) => d.collected))}</TableCell>
            <TableCell align="right">{inr(sum(b.ledger.flex, (d) => d.collected))}</TableCell>
          </TableRow>
        </TableBody>
      </Table>
    </Section>
  );
}

function LeadTime({ b, day }: { b: MerchantBundle; day: number }) {
  const high = b.alerts.galla.find((e) => e.kind === 'high')?.t;
  const missed = b.alerts.today.find((e) => e.kind === 'first_missed')?.t;
  if (high == null || missed == null || day < high) return null;
  return (
    <Alert severity="error" sx={{ mt: 1.5 }}>
      <b>Galla flagged High {missed - high} days before the first missed payment</b> (day {high} vs day {missed}).
    </Alert>
  );
}

const DOT: Partial<Record<AlertEvent['kind'], 'success' | 'warning' | 'error' | 'primary' | 'secondary'>> = {
  normal: 'success', medium: 'warning', high: 'error', first_missed: 'error', dpd30: 'error',
  lender_notified: 'secondary', merchant_informed: 'primary', aa_requested: 'primary', aa_resolved: 'success',
};

function Events({ title, events, day, active }: { title: string; events: AlertEvent[]; day: number; active: boolean }) {
  const shown = events.filter((e) => e.t <= day);
  return (
    <Box sx={{ flex: 1, border: `1px solid ${active ? SKY : BORDER}`, borderRadius: 2, p: 1, opacity: active ? 1 : 0.7 }}>
      <Typography variant="subtitle2" sx={{ px: 1 }}>{title}</Typography>
      <Timeline sx={{ p: 0, m: 0, '& .MuiTimelineItem-root:before': { flex: 0, p: 0 } }}>
        {shown.map((e, i) => (
          <TimelineItem key={e.kind + e.t}>
            <TimelineSeparator>
              <TimelineDot color={DOT[e.kind] ?? 'grey'} />
              {i < shown.length - 1 && <TimelineConnector />}
            </TimelineSeparator>
            <TimelineContent sx={{ px: 1 }}>
              <Typography variant="caption" color="text.secondary">Day {e.t} · {e.date}</Typography>
              <Typography variant="body2">{e.label}</Typography>
            </TimelineContent>
          </TimelineItem>
        ))}
      </Timeline>
    </Box>
  );
}

type Shock = { dropPct: number; paytmShareDropPct: number; startDay: number };

function ShockDialog({ open, onClose, onRun }: { open: boolean; onClose: () => void; onRun: (p: Shock) => Promise<void> }) {
  const [p, setP] = useState<Shock>({ dropPct: 40, paytmShareDropPct: 0, startDay: 120 });
  const [busy, setBusy] = useState(false);
  const run = () => { setBusy(true); onRun(p).finally(() => setBusy(false)); };
  const sl = (k: keyof Shock, label: string, min: number, max: number) => (
    <Box key={k} sx={{ mt: 1 }}>
      <Typography variant="body2">{label}: <b>{p[k]}{k === 'startDay' ? '' : '%'}</b></Typography>
      <Slider value={p[k]} min={min} max={max} disabled={busy} valueLabelDisplay="auto" aria-label={label}
        onChange={(_, v) => setP({ ...p, [k]: v as number })} />
    </Box>
  );
  return (
    <Dialog open={open} onClose={busy ? undefined : onClose} fullWidth maxWidth="xs">
      <DialogTitle>Custom shock (live)</DialogTitle>
      <DialogContent>
        {sl('dropPct', 'Drop in total sales', 0, 70)}
        {sl('paytmShareDropPct', 'Drop in Paytm share', 0, 70)}
        {sl('startDay', 'Starts on loan day', 30, 300)}
        {busy && (
          <Stack direction="row" spacing={1.5} sx={{ alignItems: 'center', mt: 1 }}>
            <CircularProgress size={20} /><Typography variant="body2">Forecasting with TimesFM…</Typography>
          </Stack>
        )}
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={busy}>Cancel</Button>
        <Button variant="contained" onClick={run} disabled={busy}>Run</Button>
      </DialogActions>
    </Dialog>
  );
}

function MerchantPhone({ b, day, onConsent }: { b: MerchantBundle; day: number; onConsent: () => void }) {
  const [te, setTe] = useState(false);
  const [notNow, setNotNow] = useState(false);
  const v = { ...b.merchantView, ...(te ? b.merchantView.te : {}) };
  const consent = b.risk[day]?.signal === 'channel_shift' && !b.aa && !notNow;
  return (
    <Section title="What the merchant sees" action={
      <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
        {b.merchantView.te && (
          <ToggleButtonGroup size="small" exclusive value={te} onChange={(_, x: boolean | null) => x != null && setTe(x)}>
            <ToggleButton value={false}>English/Hinglish</ToggleButton>
            <ToggleButton value={true}>తెలుగు</ToggleButton>
          </ToggleButtonGroup>
        )}
        <Chip size="small" label="Private app + SMS only" />
      </Stack>
    }>
      <Box sx={{ mx: 'auto', maxWidth: 340, border: `10px solid ${NAVY}`, borderRadius: 6, p: 2, bgcolor: '#fff' }}>
        <img src="/logo.png" alt="Galla Credit" style={{ height: 24 }} />
        {consent ? (
          <>
            <Chip size="small" variant="outlined" label="Mock AA consent screen" sx={{ mt: 1 }} />
            <Typography sx={{ fontSize: 20, fontWeight: 700, mt: 1 }}>Share bank statements?</Typography>
            <Typography variant="body2" sx={{ my: 1 }}>
              Your Paytm sales have fallen. Galla wants to see 12 months of credits into your bank account, through an
              Account Aggregator (RBI-regulated), only to check your total income.
            </Typography>
            <Table size="small">
              <TableBody>
                {([['Purpose', 'Loan monitoring'], ['Duration', 'One-time, 12 months of data'],
                  ['Data', 'Account statements (credits only shown to lender)']] as const).map(([k, x]) => (
                  <TableRow key={k}><TableCell>{k}</TableCell><TableCell>{x}</TableCell></TableRow>
                ))}
              </TableBody>
            </Table>
            <Stack direction="row" spacing={1} sx={{ mt: 1.5 }}>
              <Button variant="contained" onClick={onConsent}>Approve</Button>
              <Button variant="outlined" onClick={() => setNotNow(true)}>Not now</Button>
            </Stack>
          </>
        ) : (
          <>
            <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>Tomorrow's payment</Typography>
            <Typography sx={{ fontSize: 30, fontWeight: 700 }}>{inr(v.tomorrowDue)}</Typography>
            <Typography variant="caption" color="text.secondary">
              Total unchanged: {inr(b.contract.total)} · minimum {inr(b.contract.floor)}, maximum {inr(b.contract.cap)}
            </Typography>
            <Alert severity="info" icon={false} sx={{ my: 1 }}><b>Why it changed:</b> {v.whyChanged}</Alert>
            <Typography variant="body2" sx={{ mb: 1 }}><b>If sales are short:</b> {v.shortfallRule}</Typography>
            <Typography variant="subtitle2">Expected dues, next 13 weeks</Typography>
            <BarChart height={140} skipAnimation hideLegend margin={{ left: 0, right: 0, top: 8, bottom: 0 }}
              xAxis={[{ data: v.nextWeeks.map((w) => w.weekStart.slice(5)), scaleType: 'band', tickLabelStyle: { fontSize: 9 } }]}
              yAxis={[{ width: 40 }]}
              series={[{ data: v.nextWeeks.map((w) => w.expectedDue), label: 'Expected due', color: NAVY, valueFormatter: money }]} />
          </>
        )}
      </Box>
      <Box sx={{ mt: 2, mx: 'auto', maxWidth: 340, bgcolor: '#F2F4F7', borderRadius: 3, p: 1.5 }}>
        <Typography variant="caption" color="text.secondary">SMS</Typography>
        <Typography variant="body2">{v.sms}</Typography>
      </Box>
    </Section>
  );
}
