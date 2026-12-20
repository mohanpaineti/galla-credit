import type { Application, MerchantBundle, MerchantSummary, Portfolio, Scenario } from './types';
import applications from '../mock/applications.json';
import queue from '../mock/merchants.json';
import portfolio from '../mock/portfolio.json';

// Big per-scenario bundles load lazily, only when the backend is unreachable.
const bundles = import.meta.glob('../mock/ramesh_*.json', { import: 'default' });

// Static demo build (Vercel, `npm run build:static`): no backend; the exported JSON is served from /data.
const STATIC = import.meta.env.VITE_STATIC === '1';
function staticUrl(path: string) {
  const [, id, rest] = path.match(/^\/merchants\/([^/?]+)(.*)$/) ?? [];
  if (!id) return `/data${path}.json`;                                   // /applications, /merchants, /portfolio
  if (rest.startsWith('/aa-consent')) return id === 'M0000' ? '/data/ramesh_switch_aa.json' : '/data/missing.json';
  return id === 'M0000' ? `/data/ramesh_${new URLSearchParams(rest.split('?')[1]).get('scenario') ?? 'base'}.json`
    : `/data/merchant_${id}.json`;
}

// Hit FastAPI; if it's down (or returns non-JSON), fall back to the bundled mock.
// A 404 is a real answer (no such merchant) and is thrown, never papered over with mock data.
export class NotFound extends Error {}
async function api<T>(path: string, fallback: () => T | Promise<T>, init?: RequestInit): Promise<T> {
  let r: Response;
  try {
    if (STATIC && path.endsWith('/decision')) return { ok: true } as T;  // decisions are in-memory demo only
    r = await fetch(STATIC ? staticUrl(path) : `/api${path}`, STATIC ? undefined : init);
  } catch {
    return fallback();                       // backend down
  }
  if (r.status === 404) throw new NotFound(path);
  try {
    if (!r.ok) throw new Error(String(r.status));
    return (await r.json()) as T;
  } catch {
    return fallback();
  }
}

// Offline mock has only Ramesh's bundles: other merchants are "not available offline", never shown as Ramesh.
const mockBundle = async (s: Scenario) => (await bundles[`../mock/ramesh_${s}.json`]()) as MerchantBundle;
const mockFor = (id: string, s: Scenario) => () => {
  if (id !== 'M0000') throw new NotFound(id);
  return mockBundle(s);
};
const post = { method: 'POST', headers: { 'Content-Type': 'application/json' } };

export const getApplications = () => api('/applications', () => applications as unknown as Application[]);
// Queue = loans not in the Low band, highest score first (same rule as api.py /api/queue, also offline).
export const getQueue = () => api('/merchants', () => queue as unknown as MerchantSummary[])
  .then((m) => m.filter((x) => x.band !== 'Low').sort((a, b) => b.score - a.score));
export const getPortfolio = () => api('/portfolio', () => portfolio as unknown as Portfolio);
export const getMerchant = (id: string, scenario: Scenario) =>
  api(`/merchants/${id}?scenario=${scenario}`, mockFor(id, scenario));
export const postAaConsent = (id: string) =>
  api(`/merchants/${id}/aa-consent`, mockFor(id, 'switch_aa'), post);
export const postDecision = (id: string, action: 'approve' | 'reject' | 'review') =>
  api<{ ok: boolean }>(`/merchants/${id}/decision`, () => ({ ok: true }), { ...post, body: JSON.stringify({ action }) });

// Live custom shock (encore). No mock fallback: any failure throws so the page can say so and show a precomputed future.
export async function simulateShock(id: string, body: { dropPct: number; paytmShareDropPct: number; startDay: number }) {
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), 15000);
  try {
    if (STATIC) throw new Error('live runs need the Python backend');
    const r = await fetch(`/api/merchants/${id}/simulate`, { ...post, body: JSON.stringify(body), signal: ctl.signal });
    if (!r.ok) throw new Error(String(r.status));
    return (await r.json()) as MerchantBundle;
  } finally {
    clearTimeout(timer);
  }
}
