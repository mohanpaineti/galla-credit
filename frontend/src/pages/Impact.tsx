import { useEffect, useState } from 'react';
import { Alert, Button, Chip, Grid, InputAdornment, Table, TableBody, TableCell, TableHead, TableRow, TextField, Typography } from '@mui/material';
import { BarChart } from '@mui/x-charts/BarChart';
import { LineChart } from '@mui/x-charts/LineChart';
import type { HoldbackDial, Portfolio } from '../api/types';
import { getPortfolio } from '../api/client';
import { Kpi, Section, inr } from '../components/ui';
import { GREY, NAVY, SKY } from '../theme';

type Row = { metric: string; a: number; b: number; unit: string; better: 'lower' | 'higher' };

// Small multiples: metrics have different units, so one mini bar chart per metric.
const Compare = ({ rows, labels }: { rows: Row[]; labels: [string, string] }) => (
  <Grid container spacing={1}>
    {rows.map((r) => (
      <Grid key={r.metric} size={{ xs: 12, sm: 6, xl: 4 }}>
        <Typography variant="subtitle2">{r.metric}</Typography>
        <Typography variant="caption" color="text.secondary">{r.unit} · {r.better} is better</Typography>
        <BarChart height={150} hideLegend skipAnimation margin={{ left: 0, right: 8, top: 20, bottom: 0 }}
          xAxis={[{ scaleType: 'band', data: labels, colorMap: { type: 'ordinal', colors: [GREY, NAVY] } }]}
          yAxis={[{ width: 52 }]}
          series={[{ data: [r.a, r.b], label: r.metric, barLabel: 'value', barLabelPlacement: 'outside' }]} />
      </Grid>
    ))}
  </Grid>
);

// The lender's risk dial: one line of Galla operating points (holdback %), today's rule as a single point.
const Dial = ({ d }: { d: HoldbackDial }) => {
  const xs = [...d.points.map((p) => p.bookCr), d.today.bookCr].sort((a, b) => a - b);
  const at = (x: number) => d.points.find((p) => p.bookCr === x);
  const pct = (h: number) => `${Math.round(h * 100)}%`;
  return (
    <Grid container spacing={2} sx={{ alignItems: "center" }}>
      <Grid size={{ xs: 12, md: 8 }}>
        <LineChart height={280} skipAnimation margin={{ left: 0, right: 16, top: 16 }}
          xAxis={[{ data: xs, scaleType: 'linear', label: '₹ disbursed (Cr)', valueFormatter: (v: number) => `₹${v} Cr` }]}
          yAxis={[{ label: 'Loss rate (%)', width: 64, valueFormatter: (v: number) => `${v.toFixed(1)}%` }]}
          series={[
            { label: 'Galla (holdback dial)', color: SKY, connectNulls: true, showMark: true,
              data: xs.map((x) => at(x)?.lossRate ?? null),
              valueFormatter: (v, { dataIndex }) => (v == null ? null : `${v}% loss at holdback ${pct(at(xs[dataIndex])!.holdback)}`) },
            { label: "Today's rule", color: NAVY, showMark: true,
              data: xs.map((x) => (x === d.today.bookCr ? d.today.lossRate : null)),
              valueFormatter: (v) => (v == null ? null : `${v}% loss`) },
          ]} />
      </Grid>
      <Grid size={{ xs: 12, md: 4 }}>
        <Typography variant="body2" color="text.secondary">Same risk as today</Typography>
        <Typography sx={{ fontWeight: 700, mb: 1.5 }}>
          Holdback {pct(d.equalLossHoldback)}: about the same lending at today's loss rate ({d.today.lossRate}%).
        </Typography>
        <Typography variant="body2" color="text.secondary">Chosen: holdback {pct(d.chosenHoldback)}</Typography>
        <Typography sx={{ fontWeight: 700 }}>
          +₹{d.extraBookCr} Cr lent; the extra lending loses {d.marginalLossRate}% vs ~{d.grossInterestRate}% interest earned.
        </Typography>
        <Typography variant="caption" color="text.secondary">
          Gross, before funding cost and fee split. The lender sets the dial.
        </Typography>
      </Grid>
    </Grid>
  );
};

const dash = (v: string | number | null | undefined) => (v == null ? '—' : v);
const rs = (v: number) => (v < 0 ? '−' : '') + inr(Math.abs(Math.round(v)));

// Stress test: does flex still beat fixed if merchants dodge more than assumed?
function Hazard({ rows }: { rows: NonNullable<Portfolio['hazardSensitivity']> }) {
  const h = rows.map((r) => ({ ...r, x: `${r.hazard}×${r.hazard === 1 ? ' (assumed)' : ''}` }));
  const chart = (height: number, fixed: number[], flex: number[], unit: string) => (
    <BarChart height={height} skipAnimation margin={{ left: 0, right: 8, top: 8 }}
      xAxis={[{ scaleType: 'band', data: h.map((r) => r.x) }]} yAxis={[{ width: 44 }]}
      series={[
        { data: fixed, label: 'Fixed daily EDI', color: GREY, valueFormatter: (v) => `${v}${unit}` },
        { data: flex, label: 'Galla flex', color: NAVY, valueFormatter: (v) => `${v}${unit}` },
      ]} />
  );
  return (
    <>
      <Typography variant="subtitle2">Loss rate (% of book) by stress-behaviour multiplier</Typography>
      {chart(230, h.map((r) => r.lossFixed), h.map((r) => r.lossFlex), '%')}
      <Typography variant="subtitle2">Squeeze days per merchant (cash left too low)</Typography>
      {chart(160, h.map((r) => r.squeezeFixed), h.map((r) => r.squeezeFlex), ' days')}
      <Typography variant="caption" color="text.secondary">
        0× = merchants never dodge under stress, 1× = our assumption, 2× = twice as bad. Lower is better.
      </Typography>
    </>
  );
}

const ForecastTable = ({ rows }: { rows: NonNullable<Portfolio['forecastMetrics']> }) => (
  <>
    <Table size="small">
      <TableHead>
        <TableRow>
          <TableCell>Model</TableCell>
          <TableCell align="right">WAPE (%)</TableCell>
          <TableCell align="right">In P10–P90 (%)</TableCell>
          <TableCell align="right">Actual ≥ P40 (%)</TableCell>
        </TableRow>
      </TableHead>
      <TableBody>
        {rows.map((m) => {
          const tfm = /timesfm/i.test(m.model);
          return (
            <TableRow key={m.model} selected={tfm} sx={{ '& td': { fontWeight: tfm ? 700 : 400 } }}>
              <TableCell>{m.model}</TableCell>
              <TableCell align="right">{dash(m.wape)}</TableCell>
              <TableCell align="right">{dash(m.coverage)}</TableCell>
              <TableCell align="right">{dash(m.aboveP40)}</TableCell>
            </TableRow>
          );
        })}
      </TableBody>
    </Table>
    <Typography variant="caption" color="text.secondary">
      WAPE: lower is better. Coverage target 80% (share of days inside P10–P90). Actual ≥ P40 target 60%. — = point forecast, no interval.
    </Typography>
  </>
);

// Live calculator: edit a placeholder, contribution per loan recomputes. Fractions are shown and edited as %.
function Assumptions({ pf }: { pf: Portfolio }) {
  const isPct = (k: string) => pf.assumptions[k] < 1;
  const init = () => Object.fromEntries(Object.entries(pf.assumptions).map(([k, v]) => [k, String(isPct(k) ? +(v * 100).toFixed(4) : v)]));
  const [vals, setVals] = useState<Record<string, string>>(init);
  const n = (k: string) => (Number(vals[k]) || 0) / (isPct(k) ? 100 : 1);
  const ci = pf.contributionInputs;
  const contrib = (x: NonNullable<Portfolio['contributionInputs']>['today']) =>
    (n('sourcingFee') * x.book + n('collectionFee') * x.collected - Math.min(x.loss, n('dlgCap') * x.book)
      - n('reviewCostPerAlert') * x.alerts - n('techCostPerLoan') * x.loans) / Math.max(x.loans, 1);
  return (
    <Section title="Assumptions" action={<Chip size="small" color="warning" label="Hypothetical" />}>
      <Table size="small">
        <TableBody>
          {Object.keys(pf.assumptions).map((k) => (
            <TableRow key={k}>
              <TableCell>{k.replace(/([A-Z])/g, ' $1').toLowerCase().replace('dlg', 'DLG')}</TableCell>
              <TableCell align="right">
                <TextField size="small" type="number" value={vals[k]} sx={{ width: 110 }}
                  onChange={(e) => setVals({ ...vals, [k]: e.target.value })}
                  slotProps={{ input: isPct(k)
                    ? { endAdornment: <InputAdornment position="end">%</InputAdornment> }
                    : { startAdornment: <InputAdornment position="start">₹</InputAdornment> } }} />
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
      {ci && (
        <Table size="small" sx={{ mt: 1 }}>
          <TableBody>
            <TableRow><TableCell>Contribution per loan, today's rule</TableCell><TableCell align="right" sx={{ whiteSpace: 'nowrap' }}>{rs(contrib(ci.today))}</TableCell></TableRow>
            <TableRow><TableCell sx={{ fontWeight: 700 }}>Contribution per loan, Galla</TableCell><TableCell align="right" sx={{ fontWeight: 700, whiteSpace: 'nowrap' }}>{rs(contrib(ci.galla))}</TableCell></TableRow>
          </TableBody>
        </Table>
      )}
      <Button size="small" onClick={() => setVals(init())} sx={{ my: 0.5 }}>Reset</Button>
      <Typography variant="caption" color="text.secondary" component="div">
        Fee and cost placeholders, not Paytm figures. Contribution per loan = sourcing fee × disbursed + collection fee × collected − DLG-borne losses − review/ops cost.
      </Typography>
    </Section>
  );
}

const ExtraTable = ({ t }: { t: NonNullable<Portfolio['extraTables']>[number] }) => (
  <Section title={t.title}>
    <Table size="small">
      <TableHead>
        <TableRow>{t.columns.map((c, i) => <TableCell key={c} align={typeof t.rows[0]?.[i] === 'string' ? 'left' : 'right'}>{c}</TableCell>)}</TableRow>
      </TableHead>
      <TableBody>
        {t.rows.map((r, i) => (
          <TableRow key={i}>
            {r.map((v, j) => <TableCell key={j} align={typeof v === 'string' ? 'left' : 'right'}>{dash(v)}</TableCell>)}
          </TableRow>
        ))}
      </TableBody>
    </Table>
    {t.note && <Typography variant="caption" color="text.secondary">{t.note}</Typography>}
  </Section>
);

export default function Impact() {
  const [pf, setPf] = useState<Portfolio | null>(null);
  useEffect(() => { getPortfolio().then(setPf); }, []);
  if (!pf) return null;

  return (
    <>
      <Typography variant="h5" gutterBottom>Business impact</Typography>
      <Alert severity="info" sx={{ mb: 2 }}>
        Synthetic portfolio with assumed behaviour and fee placeholders. Illustrates the mechanism, not real-world performance.
      </Alert>
      <Grid container spacing={2}>
        {pf.kpis.map((k) => (
          <Grid key={k.label} size={{ xs: 12, sm: 6, lg: 12 / 5 }}><Kpi label={k.label} value={k.value} hint={k.hint} /></Grid>
        ))}
        <Grid size={{ xs: 12, lg: 6 }}>
          <Section title="Underwriting: today's rule vs Galla" action={<Chip size="small" label="Same applicant pool" />}>
            <Compare labels={["Today's rule", 'Galla']}
              rows={pf.underwriting.map((r) => ({ ...r, a: r.today, b: r.galla }))} />
          </Section>
        </Grid>
        <Grid size={{ xs: 12, lg: 6 }}>
          <Section title="Repayment policy: fixed daily vs Galla flex" action={<Chip size="small" label="Policy-neutral outcomes" />}>
            <Compare labels={['Fixed daily EDI', 'Galla flex']}
              rows={pf.policyComparison.map((r) => ({ ...r, a: r.fixed, b: r.flex }))} />
          </Section>
        </Grid>
        {pf.holdbackDial && (
          <Grid size={12}>
            <Section title="Risk dial: how much to lend" action={<Chip size="small" label="Holdback = share of conservative Paytm income for repayment" />}>
              <Dial d={pf.holdbackDial} />
            </Section>
          </Grid>
        )}
        {pf.hazardSensitivity?.length ? (
          <Grid size={{ xs: 12, lg: 6 }}>
            <Section title="Does flex still win if merchants behave worse?" action={<Chip size="small" label="Stress test" />}>
              <Hazard rows={pf.hazardSensitivity} />
            </Section>
          </Grid>
        ) : null}
        {pf.forecastMetrics?.length ? (
          <Grid size={{ xs: 12, lg: 6 }}>
            <Section title="Forecast accuracy">
              <ForecastTable rows={pf.forecastMetrics} />
            </Section>
          </Grid>
        ) : null}
        <Grid size={{ xs: 12, lg: 6 }}>
          <Section title="Loss rate by merchant type">
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>Archetype</TableCell>
                  <TableCell align="right">Loss, fixed (%)</TableCell>
                  <TableCell align="right">Loss, flex (%)</TableCell>
                  <TableCell align="right">Flagged early (%)</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {pf.byArchetype.map((a) => (
                  <TableRow key={a.archetype}>
                    <TableCell>{a.archetype}</TableCell>
                    <TableCell align="right">{a.fixedLossRate}</TableCell>
                    <TableCell align="right">{a.flexLossRate}</TableCell>
                    <TableCell align="right">{a.flaggedEarly}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </Section>
        </Grid>
        <Grid size={{ xs: 12, md: 6, lg: 3 }}>
          <Section title="Early-warning model">
            {pf.risk.map((r) => (
              <div key={r.metric} style={{ marginBottom: 12 }}>
                <Typography variant="body2" color="text.secondary">{r.metric}</Typography>
                <Typography sx={{ fontSize: 24, fontWeight: 700 }}>{r.value}</Typography>
                {r.note && <Typography variant="caption" color="text.secondary">{r.note}</Typography>}
              </div>
            ))}
          </Section>
        </Grid>
        <Grid size={{ xs: 12, md: 6, lg: 3 }}><Assumptions pf={pf} /></Grid>
        {pf.extraTables?.map((t) => <Grid key={t.title} size={{ xs: 12, lg: 6 }}><ExtraTable t={t} /></Grid>)}
      </Grid>
    </>
  );
}
