import type { Application, MerchantBundle, MerchantSummary, Portfolio, Scenario } from './types';
import applications from '../mock/applications.json';
import queue from '../mock/merchants.json';
import portfolio from '../mock/portfolio.json';

// Big per-scenario bundles load lazily, only when the backend is unreachable.
const bundles = import.meta.glob('../mock/ramesh_*.json', { import: 'default' });

// Hit FastAPI; if it's down (or returns non-JSON), fall back to the bundled mock.
// A 404 is a real answer (no such merchant) and is thrown, never papered over with mock data.
export class NotFound extends Error {}
async function api<T>(path: string, fallback: () => T | Promise<T>, init?: RequestInit): Promise<T> {
  let r: Response;
  try {
    r = await fetch(`/api${path}`, init);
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
export const getQueue = () => api('/queue', () => queue as unknown as MerchantSummary[]);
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
    const r = await fetch(`/api/merchants/${id}/simulate`, { ...post, body: JSON.stringify(body), signal: ctl.signal });
    if (!r.ok) throw new Error(String(r.status));
    return (await r.json()) as MerchantBundle;
  } finally {
    clearTimeout(timer);
  }
}
