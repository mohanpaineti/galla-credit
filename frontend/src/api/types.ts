// API contract between FastAPI (api.py / export.py) and the frontend. Frozen at hour 2:
// change it only together with export.py. All money in ₹, dates ISO "YYYY-MM-DD".

export type Band = 'Low' | 'Medium' | 'High';
export type Signal = 'none' | 'seasonal' | 'decline' | 'channel_shift' | 'resolved_aa';
export type Scenario = 'base' | 'seasonal' | 'decline' | 'switch' | 'switch_aa';
export type Decision = 'approve' | 'reduce' | 'decline';

export interface MerchantSummary {
  id: string;
  name: string;
  city: string;
  storeType: string;
  loanAmount: number;
  score: number;          // 0–100 risk score (not a probability)
  band: Band;
  signal: Signal;
  topReason: string | null;
  dpd: number;
  daysSinceAlert: number | null;
  owner: string | null;
}

export interface Application {
  id: string;
  name: string;
  city: string;
  storeType: string;
  requested: number;
  meanQr: number;          // avg daily Paytm QR income
  p40Level: number;        // conservative daily forecast level
  activeDailyLoans: number;
  limit: LimitDecision;
}

export interface LimitDecision {
  requested: number;
  decision: Decision;
  limit: number;
  todayLimit: number;      // assumed proxy for today's rule
  binding: string | null;  // plain-language binding constraint
  reasons: string[];       // decline reasons
  caps: Record<string, number>;
  merchantMessage: string; // what the merchant is told (D10)
}

export interface Contract {
  principal: number;
  tenureDays: number;
  originDate: string;
  edi: number;
  total: number;           // same for fixed and flex (D2)
  floor: number;
  cap: number;
  kRupees: number;         // max deferral
  sweepCap: number;        // 0.5 = 50% of a day's Paytm settlement
  aprInclFee: number;      // 0.282 = 28.2%
}

export interface HistoryPoint { date: string; qr: number }

export interface ForecastPoint {
  date: string;
  p10: number; p40: number; p50: number; p60: number; p90: number;
  actual: number | null;
}

export interface LedgerDay {
  t: number;               // day of loan, 0-based
  date: string;
  qr: number;              // Paytm QR settlement that day
  due: number;
  collected: number;
  sweep: number;
  autopay: number;
  bounce: boolean;
  overdue: number;
  dpd: number;
  paidCum: number;
  refPaidCum: number;      // fixed-EDI reference path
  lag: number;
  cashLeft: number;        // merchant's cash after repayment and running costs
  squeeze: boolean;
}

export interface RiskDay {
  t: number;
  date: string;
  score: number;
  band: Band;
  signal: Signal;
  reasons: string[];       // top 3, plain language
}

export interface AlertEvent {
  t: number;
  date: string;
  kind: 'normal' | 'medium' | 'high' | 'lender_notified' | 'merchant_informed'
      | 'aa_requested' | 'aa_resolved' | 'first_missed' | 'dpd30';
  label: string;
}

export interface MerchantView {
  tomorrowDue: number;
  nextWeeks: { weekStart: string; expectedDue: number }[];  // next ~13 weeks
  sms: string;
  shortfallRule: string;
  whyChanged: string;
  te?: { sms: string; shortfallRule: string; whyChanged: string };   // Telugu copy
}

export interface MerchantBundle {
  merchant: {
    id: string; name: string; city: string; storeType: string;
    vintageDays: number; bureauScore: number; qrProviders: string[];
  };
  scenario: Scenario;
  scenarioLabel: string;
  shockDay: number | null;         // loan day the shock starts
  limit: LimitDecision;
  contract: Contract;
  history: HistoryPoint[];          // 180 days before the loan
  forecast: ForecastPoint[];        // 30 days from origination
  festivals: { date: string; name: string }[];
  ledger: { fixed: LedgerDay[]; flex: LedgerDay[] };
  risk: RiskDay[];                  // Galla monitoring, daily
  alerts: { today: AlertEvent[]; galla: AlertEvent[] };
  aa: { date: string; aaCredits: number; paytmQr: number }[] | null;  // only after consent
  merchantView: MerchantView;
}

export interface Kpi { label: string; value: string; hint?: string }

export interface Portfolio {
  kpis: Kpi[];
  policyComparison: {        // fixed vs flex, policy-neutral (§7.1)
    metric: string; fixed: number; flex: number; unit: string; better: 'lower' | 'higher';
  }[];
  underwriting: {            // today's rule vs Galla (§7.2)
    metric: string; today: number; galla: number; unit: string; better: 'lower' | 'higher';
  }[];
  byArchetype: { archetype: string; fixedLossRate: number; flexLossRate: number; flaggedEarly: number }[];
  risk: { metric: string; value: number; note?: string }[];
  assumptions: Record<string, number>;   // fee/cost placeholders (hypothetical)
  holdbackDial?: HoldbackDial | null;      // lender's risk dial (backtest.holdback_sweep)
  // hazard = multiplier on stressed-merchant misbehaviour (1 = assumed); loss in % of book
  hazardSensitivity?: { hazard: number; lossFixed: number; lossFlex: number; squeezeFixed: number; squeezeFlex: number; bouncesFixed: number; bouncesFlex: number }[];
  // all %: WAPE lower is better; coverage = actual inside P10–P90 (target 80); aboveP40 = actual ≥ P40 (target 60)
  forecastMetrics?: { model: string; wape: number | null; coverage: number | null; aboveP40: number | null }[];
  contributionInputs?: Record<'today' | 'galla', { book: number; collected: number; loss: number; alerts: number; loans: number }>;
  extraTables?: { title: string; note?: string; columns: string[]; rows: (string | number | null)[][] }[];
  synthetic: true;
}

export interface HoldbackDial {
  points: { holdback: number; bookCr: number; lossRate: number }[];   // Galla limit + flex, per holdback
  today: { bookCr: number; lossRate: number };                         // today's rule + fixed EDI
  chosenHoldback: number;
  equalLossHoldback: number;
  extraBookCr: number;           // at the chosen holdback, vs today
  extraLossCr: number;
  marginalLossRate: number | null;   // % loss on the extra lending
  grossInterestRate: number;         // % of principal earned over the tenure at the contract rate
}
