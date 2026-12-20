import { useEffect, useState } from 'react';
import { Card, Grid, Typography } from '@mui/material';
import { DataGrid, type GridColDef } from '@mui/x-data-grid';
import type { MerchantSummary, Portfolio } from '../api/types';
import { getPortfolio, getQueue } from '../api/client';
import { BandChip, Kpi, SignalChip, inr } from '../components/ui';

const cols: GridColDef<MerchantSummary>[] = [
  { field: 'name', headerName: 'Merchant', flex: 1, minWidth: 160, renderCell: (p) => <span>{p.row.name}<br /><small>{p.row.city}</small></span> },
  { field: 'loanAmount', headerName: 'Loan', width: 100, valueFormatter: (v: number) => inr(v) },
  { field: 'band', headerName: 'Band', width: 110, renderCell: (p) => <BandChip band={p.row.band} /> },
  { field: 'score', headerName: 'Score', width: 70, type: 'number' },
  { field: 'signal', headerName: 'Signal type', width: 190, renderCell: (p) => <SignalChip signal={p.row.signal} /> },
  { field: 'topReason', headerName: 'Top reason', flex: 2, minWidth: 150 },
  { field: 'dpd', headerName: 'DPD', width: 60, type: 'number' },
  { field: 'daysSinceAlert', headerName: 'Since alert', width: 100, type: 'number', valueFormatter: (v: number | null) => (v == null ? '—' : `${v} d`) },
  { field: 'owner', headerName: 'Owner', width: 110, valueFormatter: (v: string | null) => v ?? 'Unassigned' },
];

export default function ActionQueue({ onOpen }: { onOpen: (id: string) => void }) {
  const [rows, setRows] = useState<MerchantSummary[]>([]);
  const [pf, setPf] = useState<Portfolio | null>(null);
  useEffect(() => { getQueue().then(setRows); getPortfolio().then(setPf); }, []);

  const book = rows.reduce((s, r) => s + r.loanAmount, 0);
  const pctHigh = rows.length ? Math.round((100 * rows.filter((r) => r.band === 'High').length) / rows.length) : 0;
  const alerts = pf?.kpis.find((k) => k.label.toLowerCase().startsWith('alerts'))?.value ?? '—';

  return (
    <>
      <Typography variant="h5" gutterBottom>Action queue</Typography>
      <Typography color="text.secondary" sx={{ mb: 2 }}>
        Merchants ranked by early-warning score. A channel shift is unverified until bank data confirms it — no action on the signal alone.
      </Typography>
      <Grid container spacing={2} sx={{ mb: 2 }}>
        <Grid size={{ xs: 12, md: 4 }}><Kpi label="Book in queue" value={inr(book)} hint={`${rows.length} merchants`} /></Grid>
        <Grid size={{ xs: 12, md: 4 }}><Kpi label="% High risk" value={`${pctHigh}%`} hint="of merchants in queue" /></Grid>
        <Grid size={{ xs: 12, md: 4 }}><Kpi label="Alerts per 100 merchants / month" value={alerts} hint="portfolio backtest (synthetic)" /></Grid>
      </Grid>
      <Card>
        <DataGrid rows={rows} columns={cols} autoHeight disableRowSelectionOnClick getRowHeight={() => 'auto'}
          pageSizeOptions={[25, 50, 100]} initialState={{ pagination: { paginationModel: { pageSize: 25 } } }}
          onRowClick={(p) => onOpen(String(p.id))} sx={{ border: 0, '& .MuiDataGrid-row': { cursor: 'pointer' }, '& .MuiDataGrid-cell': { py: 1, whiteSpace: 'normal', display: 'flex', alignItems: 'center' } }} />
      </Card>
    </>
  );
}
