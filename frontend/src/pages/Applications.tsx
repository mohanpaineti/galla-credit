import { useEffect, useState } from 'react';
import { Alert, Box, Card, CardActionArea, CardContent, Grid, Stack, Typography } from '@mui/material';
import type { Application } from '../api/types';
import { getApplications } from '../api/client';
import { DecisionChip, inr } from '../components/ui';

const Amount = ({ label, value, strong }: { label: string; value: number; strong?: boolean }) => (
  <Box>
    <Typography variant="caption" color="text.secondary">{label}</Typography>
    <Typography sx={{ fontSize: strong ? 22 : 18, fontWeight: strong ? 700 : 600, color: strong ? 'primary.main' : 'secondary.main' }}>
      {inr(value)}
    </Typography>
  </Box>
);

export default function Applications({ onOpen }: { onOpen: (id: string) => void }) {
  const [apps, setApps] = useState<Application[]>([]);
  useEffect(() => { getApplications().then(setApps); }, []);

  return (
    <>
      <Typography variant="h5" gutterBottom>New applications</Typography>
      <Typography color="text.secondary" sx={{ mb: 2 }}>
        Limits sized on conservative Paytm income, margin and existing loans — side by side with today's rule-based limit.
      </Typography>
      <Grid container spacing={2}>
        {apps.map((a) => {
          const card = (
            <CardContent>
              <Stack direction="row" sx={{ justifyContent: 'space-between', alignItems: 'flex-start', mb: 1 }}>
                <Box>
                  <Typography variant="h6">{a.name}</Typography>
                  <Typography variant="body2" color="text.secondary">
                    {a.city} · {a.storeType} · avg Paytm QR {inr(a.meanQr)}/day · {a.activeDailyLoans} other daily loan{a.activeDailyLoans === 1 ? "" : "s"}
                  </Typography>
                </Box>
                <DecisionChip d={a.limit.decision} />
              </Stack>
              <Stack direction="row" spacing={3} sx={{ my: 1.5 }}>
                <Amount label="Requested" value={a.limit.requested} />
                <Amount label="Galla limit" value={a.limit.limit} strong />
                <Amount label="Today's rule" value={a.limit.todayLimit} />
              </Stack>
              {a.limit.binding && (
                <Typography variant="body2"><b>Limited by:</b> {a.limit.binding}</Typography>
              )}
              {a.limit.reasons.length > 0 && (
                <Box component="ul" sx={{ my: 0.5, pl: 2.5 }}>
                  {a.limit.reasons.map((r) => <li key={r}><Typography variant="body2">{r}</Typography></li>)}
                </Box>
              )}
              <Alert severity={a.limit.decision === 'decline' ? 'warning' : 'info'} icon={false} sx={{ mt: 1.5 }}>
                <Typography variant="caption" sx={{ fontWeight: 600 }}>Message to merchant</Typography>
                <Typography variant="body2">{a.limit.merchantMessage}</Typography>
              </Alert>
              {a.id === 'M0000' && (
                <Typography variant="body2" color="primary" sx={{ mt: 1, fontWeight: 600 }}>Open merchant view →</Typography>
              )}
            </CardContent>
          );
          return (
            <Grid key={a.id} size={{ xs: 12, lg: 6 }}>
              <Card sx={{ height: '100%' }}>
                {a.id === 'M0000' ? <CardActionArea onClick={() => onOpen(a.id)}>{card}</CardActionArea> : card}
              </Card>
            </Grid>
          );
        })}
      </Grid>
    </>
  );
}
