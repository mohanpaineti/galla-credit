import { useState } from 'react';
import { AppBar, Box, Chip, Drawer, List, ListItemButton, ListItemIcon, ListItemText, Toolbar, Typography } from '@mui/material';
import AssignmentOutlined from '@mui/icons-material/AssignmentOutlined';
import NotificationsActiveOutlined from '@mui/icons-material/NotificationsActiveOutlined';
import StorefrontOutlined from '@mui/icons-material/StorefrontOutlined';
import InsightsOutlined from '@mui/icons-material/InsightsOutlined';
import Applications from './pages/Applications';
import ActionQueue from './pages/ActionQueue';
import Merchant from './pages/Merchant';
import Impact from './pages/Impact';
import { BORDER } from './theme';

const PAGES = [
  { key: 'applications', label: 'Applications', icon: <AssignmentOutlined /> },
  { key: 'queue', label: 'Action queue', icon: <NotificationsActiveOutlined /> },
  { key: 'merchant', label: 'Merchant', icon: <StorefrontOutlined /> },
  { key: 'impact', label: 'Business impact', icon: <InsightsOutlined /> },
] as const;
type Page = (typeof PAGES)[number]['key'];
const DRAWER = 220;

export default function App() {
  const [page, setPage] = useState<Page>('applications');
  const [merchantId, setMerchantId] = useState('M0000');
  const openMerchant = (id: string) => { setMerchantId(id); setPage('merchant'); };

  return (
    <Box sx={{ display: 'flex' }}>
      <AppBar position="fixed" color="inherit" elevation={0}
        sx={{ zIndex: (t) => t.zIndex.drawer + 1, bgcolor: '#fff', borderBottom: `1px solid ${BORDER}` }}>
        <Toolbar sx={{ gap: 2 }}>
          <img src="/logo.png" alt="Galla Credit" style={{ height: 36 }} />
          <Typography variant="h6" color="secondary" sx={{ borderLeft: `1px solid ${BORDER}`, pl: 2 }}>Lender Console</Typography>
          <Box sx={{ flex: 1 }} />
          <Chip size="small" variant="outlined" color="secondary" label="Synthetic data — demo" />
        </Toolbar>
      </AppBar>
      <Drawer variant="permanent"
        sx={{ width: DRAWER, flexShrink: 0, '& .MuiDrawer-paper': { width: DRAWER, boxSizing: 'border-box', borderColor: BORDER } }}>
        <Toolbar />
        <List sx={{ px: 1 }}>
          {PAGES.map((p) => (
            <ListItemButton key={p.key} selected={page === p.key} onClick={() => setPage(p.key)} sx={{ borderRadius: 2, mb: 0.5 }}>
              <ListItemIcon sx={{ minWidth: 36, color: page === p.key ? 'primary.main' : 'text.secondary' }}>{p.icon}</ListItemIcon>
              <ListItemText primary={p.label} />
            </ListItemButton>
          ))}
        </List>
      </Drawer>
      <Box component="main" sx={{ flex: 1, minWidth: 0, p: 3 }}>
        <Toolbar />
        {page === 'applications' && <Applications onOpen={openMerchant} />}
        {page === 'queue' && <ActionQueue onOpen={openMerchant} />}
        {page === 'merchant' && <Merchant id={merchantId} />}
        {page === 'impact' && <Impact />}
      </Box>
    </Box>
  );
}
