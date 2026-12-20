# Galla Credit — Implementation Plan & TODOs (v4)

Paytm AI Hackathon build plan. Source idea: [PROBLEM_STATEMENT.md](PROBLEM_STATEMENT.md). Review of v1: [PLAN_REVIEW.md](PLAN_REVIEW.md) — all critical and important findings are folded in below (see "Changes from review" at the end).
v3: TimesFM on the Mac GPU (Apple M4, MPS), React + Material UI frontend in the Paytm theme with the project's [logo.png](logo.png).
v5: product rules updated from 8 simulated merchant-persona interviews — [interviews/SYNTHESIS.md](interviews/SYNTHESIS.md) (see "Changes in v5" at the end).
v4: re-framed as a **merchant credit intelligence platform for lenders**, using the team's business-value and problem-validation research (see "Product definition" below and "Changes in v4" at the end).

**Goal for demo day:** show a lender console that (1) sizes a loan on real repayment capacity and can say no, (2) adapts repayments inside the contract, and (3) tells a seasonal dip, a genuine decline and a healthy switch to another QR apart — on one merchant, Ramesh Kirana Store, with three possible futures.
Backed by a portfolio backtest on **policy-neutral outcomes** and **Paytm business KPIs**: disbursement at equal loss rate, loss / DLG exposure, clean completions (repeat-eligible), alert workload, and risk-adjusted contribution per loan.

**Assumptions** (change if wrong): **48 h hackathon, 2–4 people (confirmed)**, **synthetic data only (confirmed — no Paytm data will be provided)**, main machine = MacBook with Apple M4 (10-core GPU, 16 GB unified memory, PyTorch MPS available), Python 3.12, Node 26.

**Priority legend:** `P0` = demo breaks without it · `P1` = makes it convincing · `P2` = only if time left.

---

## Product definition (read this first)

### Positioning
**Galla Credit — AI-powered Merchant Credit Intelligence Platform** for Paytm and its lending partners.
It helps lenders decide how much a merchant can safely repay, adapt repayments within agreed terms, and spot repayment stress before it becomes default.
- Not "an app that changes daily instalments", not "AI that forecasts income". TimesFM and LightGBM are implementation choices; the pitch leads with the lender and merchant outcome.
- Never promise to eliminate defaults. Promise **better risk-adjusted lending outcomes than today's approach**, and show it.

### Problem statement (pitch wording)
"Small merchants don't have predictable cash flows, but their loan obligations rarely account for that. Lenders see only part of a merchant's income (Paytm QR), can't tell a seasonal dip from a real decline or a switch to another QR, and usually learn about stress only after repayments fail. Galla Credit gives lenders the intelligence to size loans on real repayment capacity, offer responsible repayment flexibility, and act on financial stress before it becomes default."

### What already exists (don't claim to invent it)
| Fact | Consequence for us |
|---|---|
| Paytm already sells merchant loans with daily instalments auto-deducted from settlements (its loan page says 7 lakh+ loans) | Our baseline is **Paytm's current fixed daily EDI product**. Galla is the intelligence layer on top: sizing, contractual flex, early warning, channel-shift handling |
| Cash-flow-based lending is an established direction: RBI MSME Expert Committee (CFL), SIDBI GST Sahay on Account Aggregator | We're not a new category; our edge is daily QR data + forecasting + early warning inside Paytm's ecosystem |
| BharatPe and PhonePe also run merchant payments + lending | Competitive slide needed |
| Merchants use several QRs (Kirana Club survey after the 2024 Paytm Payments Bank restrictions: 42% of kiranas using alternatives) | A Paytm-QR drop is an **uncertainty signal**, not proof of distress or misconduct |
| Indian borrowers stack several daily-EDI loans (Reddit r/IndiaFinance "loan trap": ₹915/day + ₹990/day + local financiers) | Limit engine must check total obligations; flexing one loan doesn't fix over-indebtedness |
| Some businesses are structurally unprofitable (salon: ₹50–55k income vs ₹1.5L costs) | Flex can't fix that — affordability check must say **no** |
| Microfinance borrowers prefer monthly repayment (MFIN FY26: 74.2% monthly) — microfinance, not kirana | Simulated personas split ~half monthly / half daily (lumpy, high-ticket businesses want monthly) → frequency is a **choice** (D6) |

### Users
- **Primary user:** lender credit, risk and collections teams (bank/NBFC), through a Paytm lender console.
- **Buyer:** Paytm's lending distribution business (sourcing and collection fees, partner economics, DLG exposure).
- **Beneficiary:** the merchant (right-sized loan, dues that follow the business, no surprise penalties).

### Business value to Paytm → KPIs the prototype must show
Paytm distributes loans; partners underwrite and fund them; Paytm earns sourcing fees, sometimes collection incentives, and carries DLG exposure on some partnerships.

| Paytm benefit | KPI | How the prototype measures it (synthetic, labelled) |
|---|---|---|
| More disbursement | approval rate and ₹ disbursed **at equal or lower loss rate** | Underwriting comparison: today's rule-based limit vs Galla limit, same applicant pool (§7.2) |
| Partner confidence | explainable alerts, lead time, coverage of defaults | Risk metrics (§6) + lender console |
| Lower losses / DLG exposure | loss proxy, DLG-borne loss | Backtest (§7) |
| Repeat borrowing (50%+ of disbursement is repeat, per Paytm Q2 FY27) | % loans completed with no DPD ≥ 30 ("clean completions" = repeat-eligible) | Backtest |
| Lower collection / monitoring cost | alerts per 100 merchants per month; % of defaults flagged early | Risk evaluation |
| Merchant engagement / retention | not measurable in a prototype | Slide only, worded as a hypothesis; never imply QR exclusivity |

**North-star metric: risk-adjusted contribution per loan distributed**
`= sourcing fee × disbursed + collection fee × collected − DLG-borne losses − review/ops cost per loan`.
Fee and cost rates are **hypothetical placeholders** on an assumptions panel; loss and workload numbers come from the backtest.

Paytm numbers for the business slide come from the team's research. **Verify each against Paytm's Q2 FY27 investor release before it goes on a slide**: financial services revenue ₹912 Cr (+49% YoY); 1.64 Cr merchant subscriptions (Sep 2026); 50%+ of merchant loan disbursement from repeat borrowers; DLG resumed with a major partner, DLG cost expected to rise.
Illustrative pilot (hypothetical): 1 lakh eligible merchants, conversion 20% → 25%, average ₹50,000 → **+₹25 Cr disbursement** — disbursement, not Paytm revenue.

### Final feature set
**Pillar 1 — Merchant Financial Intelligence**
- **F1** Cash-flow profile + 30-day quantile forecast (TimesFM) — `P0`
- **F2** Affordability and limit recommendation: settlement holdback, margin check, bureau obligations, **loan-stacking check** (other daily-EDI loans, recent inquiries), binding constraint, side by side with today's rule-based limit. Can say **no** — and explains it to the merchant in plain words, with what they *can* get and when to reapply (D10) — `P0`
- **F3** Total-income view with Account Aggregator consent: synthetic AA bank credits (Paytm QR + other UPI + cash deposits) — `P0` for the demo merchant, `P1` as a model feature

**Pillar 2 — Adaptive Repayment Intelligence**
- **F4** Flex schedule inside the contract — **opt-in**; fixed daily stays the default for steady merchants (D6):
  - **"Same total, guaranteed"** (D2): total repayable fixed at sign-up; flex changes *when*, not *how much*.
  - Floor/cap, deferral cap K, window closes 60 days before maturity, no extension, no balloon.
  - **Sweep cap** (D4): never more than 50% of a day's Paytm settlement; rest by AutoPay from the bank.
  - Shortfall rule written in plain words on the merchant card (D3).
  - Plans: flexible daily (`P0`) or **seasonal monthly** (same rule, collected once a month — `P1`) — `P0`
- **F5** Repayment comparator: today's fixed daily EDI vs Galla flex (vs %-of-settlement `P1`), including **merchant cash left after repayment** and **bounces avoided** — `P0`
- **F5b** Merchant schedule view: tomorrow's exact due (published T−1) + **next 3 months of expected dues by week** (D5) — `P1`

**Pillar 3 — Predictive Credit Risk**
- **F6** Early-warning score + reason families + **signal type**: *Expected seasonal dip* / *Income decline* / *Channel shift (unverified)* — `P0`
- **F7** Lender action queue: alerts ranked by risk; actions = assign review, request AA consent, **private** outreach (app/SMS first, call only by appointment with a help-first script — D9). Never auto-penalise; no score-triggered concessions — `P0`

**Business layer**
- **F8** Business impact view: KPIs above from the backtest (`P0`) + interactive assumptions panel for contribution per loan (`P1`)

**Merchant communication — private channels only (D1)**
- **F9** In-app card (this week's dues, why they changed, shortfall rule, help line) + SMS mock. **No loan messages on the Soundbox** — every persona found even a neutral speaker message embarrassing in front of customers — `P1`
- **F10** AA consent screen (merchant side): optional, one-time, sales credits only, revocable, "never used to penalise you" (D8) — `P1` (lender-side consent button is `P0`)

**Target segment for the pitch (D7):** seasonal, volatile and multi-channel merchants — where simulated pain was 4–5/5 — not "all merchants". Steady merchants keep fixed daily.

**Not building:** Soundbox voice, real AA integration, merchant onboarding, collections dialer, debt-consolidation product (lender's decision).

### Demo: one merchant, three futures
Ramesh Kirana Store, Hyderabad. Asked for ₹2L, Galla recommends ₹1.55L (today's rule would give a different number — shown side by side). At tenure day ~120 his **Paytm QR income drops ~40% in all three futures** — same first signal, different truth:

| Future | What's really happening | Today (fixed daily EDI) | Galla Credit |
|---|---|---|---|
| **A. Seasonal dip** | Monsoon slowdown, recovers into the festival season | Same EDI every day → squeeze days, bounces, maybe DPD | Forecast expected the dip → dues lower inside floor/cap, catch-up later, balance on track, **no alert** |
| **B. Genuine decline** | New competitor nearby; sales and customers fall | Problem found at ~30 DPD | **High alert ~day 12** with reasons, lender review **before any missed payment** |
| **C. Healthy QR switch** | Customers moved to PhonePe; total sales slightly up | Looks like decline → wrong flag, or nothing | **"Channel shift (unverified)"**, Medium; lender requests AA consent → bank credits stable → back to Low, **no penalty**; collection leans on AutoPay fallback |

Day numbers are targets; the code produces the real ones. Plus one responsible-lending beat at application: another applicant already paying two daily loans → **declined** (loan stacking).

### Validation plan (synthetic data shows the mechanism, not the problem)
- **Merchant interviews — done as simulation:** 8 AI-role-played merchant personas (kirana, tea stall, saree shop, mobile shop, bakery, dhaba, salon, hardware) answered [interviews/GUIDE.md](interviews/GUIDE.md); findings and decisions D1–D11 in [interviews/SYNTHESIS.md](interviews/SYNTHESIS.md). On slides they're **"simulated merchant personas (AI role-play)"** — never presented as real interviews or survey counts. If anyone on the team can talk to 2–3 real shopkeepers during the 48 h, ask Q6 (*"If your shop makes ₹500 today…?"*) and add the answers as real quotes.
- **Evidence slide:** RBI MSME Expert Committee (cash-flow lending), IIM-B Ramanagaram financial diaries (27% of fresh borrowing repays old debt), MFIN FY26, Kirana Club QR survey, Reddit posts labelled as self-selected anecdotes. Quora wasn't reviewed — don't cite it.
- **Synthetic data honesty:** anchor generator ranges to public figures where possible; list which numbers are assumptions.
- **Real-data ready:** the generator writes the schema a real Paytm extract would have (§2.2). If the hackathon provides sample data, swap it in through the same loader.

---

## 0. Fixed numbers (single source of truth: `config.py`)

The brief's illustrative numbers don't reconcile. Every number on a slide must be printed by code from `config.py`.

| Item | Value | Note |
|---|---|---|
| Interest | 24% p.a., daily reducing balance | Effective annual ≈ 27.1%. KFS "APR" must include processing fee — compute it, don't say "24% APR" |
| Tenure / collection days | 365 days, collect every day | `COLLECTION_DAYS` knob (e.g. skip Sundays) |
| EDI factor | `r_d / (1 − (1+r_d)^−N)` = **0.0030825** | r_d = 0.24/365 |
| ₹2L reference EDI | **₹616.51/day**, total paid ₹2,25,025 | Brief's ₹500/day can't repay ₹2L (365 × 500 = ₹1.82L) |
| Ramesh (target values, code decides) | mean QR ≈ ₹2,800/day, 30-day P40 level ≈ ₹2,400/day | |
| Settlement holdback % | 20% | Renamed from "FOIR": it measures collectability, not affordability |
| Ramesh flex limit | 0.2 × 2,400 / 0.0030825 = ₹1,55,716 → **₹1,55,000** (round down to ₹5k) | Binding constraint: holdback |
| Ramesh today's-rule limit (assumed proxy) | 1.5 × monthly avg QR = 1.5 × ₹84,000 = ₹1,26,000 → **₹1,25,000** | Pitch: Galla lends more where cash flow supports it, and declines the over-leveraged applicant today's rule would approve |
| Ramesh EDI at sanctioned ₹1,55,000 | **₹478/day**; floor 0.25× = ₹119; cap 2× = ₹956 | All demo bars use sanctioned amount, not ₹617 |
| Ramesh total repayable | ₹477.79 × 365 = **₹1,74,394** — same under fixed and flex (D2) | Printed once on the KFS card and the merchant's SMS |
| Sweep cap | 50% of a day's Paytm settlement (D4) | Rest via AutoPay from bank |
| Margin (affordability) check | 12% × (2,800 / 0.6 digital-share prior) = ₹560 ≥ ₹478 ✓ | Digital-share prior per store type = stated assumption; AA data replaces it |
| Policy cap | 2 × monthly avg QR = ₹1,68,000 | Not binding for Ramesh |
| Deferral limit K | 30 × EDI (₹14,334 for Ramesh) | Beyond K: no more deferral + lender review. Was 10 in v4: build test showed 10 runs out two weeks into a monsoon dip (stress days 33 → 29); 30 gives 33 → 3 for a lender NPV cost of ~₹1,060 (0.7% of the loan) |
| Deferral window closes | 60 days before maturity | Prevents final-month crunch |
| Demo "today's repayment" | ₹250 | Must be ≥ floor; comes from schedule, not hard-coded |
| Risk score | derived from model vs frozen reference distribution | Never hard-code "68/100" |

Story fixes:
- Languages: Hindi + Telugu (Hyderabad). Brief §8 says Malayalam — say on the slide that we chose Telugu for the Hyderabad merchant; Malayalam = P2.
- No loan messages on the Soundbox (D1, see §9).

TODO
- [x] `P0` `config.py`: interest, fee, tenure, collection days, holdback %, margin %, digital-share priors, policy cap, floor/cap multipliers, K, deferral-window close, quantile (P40), label definitions, behavioural-hazard params, alert thresholds, demo merchant id, seeds.
- [x] `P0` `print_demo_numbers()` → the table above, regenerated from code; slides copy from its output.

---

## 1. Repo layout (flat)

```
GallaCredit/
  config.py        # all constants
  data_gen.py      # synthetic world → data/observed.parquet, data/truth.parquet
  forecast.py      # Forecaster interface: Baseline (MA-28 × weekday) + TimesFM 2.5; metrics
  loan.py          # limit engine, EDI, flex schedule rule, ledger simulator (fixed/flex/%-settlement)
  risk.py          # snapshots, labels, LightGBM, grouped SHAP reason codes, score bands
  backtest.py      # policy-neutral portfolio comparison; risk model eval; lead time
  export.py        # precompute one JSON bundle per (merchant, scenario) + portfolio.json → data/api/
  api.py           # FastAPI: serves data/api/*.json, decisions, live encore, and the built frontend
  logo.png         # source logo (provided)
  frontend/        # React + Vite + TypeScript + Material UI (see §8)
  interviews/      # simulated merchant-persona interviews + SYNTHESIS.md
  data/ models/ reports/
  requirements.txt # pin timesfm[torch]==3.0.2 (ships the 2.5 class), lightgbm, shap, fastapi, uvicorn, pandas, pyarrow
```

**Pluggable forecaster (key to the timeline):** everything downstream calls
`forecaster.predict(series_list, horizon) -> quantiles (n, h, 9)` (P10..P90). Build and test the whole pipeline with the **Baseline** forecaster first; swap in TimesFM when its background batch finishes.

**Precompute, then serve.** Python does all modelling offline; `export.py` writes JSON bundles; FastAPI mostly serves those files. The frontend never waits on a model except in the optional live encore. No database: decisions live in memory (a dict) — fine for a demo.

---

## 2. Synthetic world (`data_gen.py`) — `P0`

Rule: **hidden truth generates outcomes; models see only what Paytm could observe.**

### 2.1 Hidden (never a feature)
- `true_income_t` — total sales (cash + all UPI)
- `digital_share` — fraction of sales that's digital (per merchant, ~0.4–0.8)
- `paytm_share_t` — fraction of digital via Paytm QR; channel shift = step-down
- `opex_t` — merchant daily operating cash need (stock purchase, rent, wages)
- `cash_buffer_t` — merchant's bank/cash buffer (pays AutoPay fallback)
- `other_debt_daily_true`
- `archetype`, `latent_health_t`, `willingness`

### 2.2 Observable (features allowed)
- `qr_inflow_t = true_income_t × digital_share × paytm_share_t` (+ noise)
- `txn_count_t`, `unique_payers_t`, `avg_ticket_t`
- ledger: `due_t`, `collected_settlement_t`, `collected_autopay_t`, `overdue_t`, `dpd_t`, `bounces_t`
- calendar: weekday, month-end, festivals (Diwali, Dussehra, Eid, Ugadi/Sankranti; Onam for Kerala cities), monsoon flag, synthetic rain index per city
- static: city, store_type (kirana + one other only), vintage, synthetic bureau score, **bureau-reported obligations = other_debt_daily_true + noise** (observable proxy; limit engine uses this, not the hidden truth)
- bureau (stacking): `active_daily_edi_loans`, `inquiries_30d` — snapshot at origination, refreshed monthly
- **Account Aggregator (F3), only after consent:** `aa_bank_credits_t` = Paytm settlements + other-UPI credits + cash deposits (≈ `true_income_t × (digital_share + cash_deposit_share)` + noise). Generated for every merchant but **masked** unless `aa_consent_date ≤ t`. ~30% of merchants consent at origination; others only when the lender requests it (demo flow) — models must handle "missing".
- **Schema = real-data contract:** these columns are what a Paytm extract would provide; `data_gen.py` and any real loader write the same parquet schema.

### 2.3 Income process
```
true_income_t = base × trend_t × weekday_t × monthend_t × festival_t × monsoon_t × shock_t × lognormal_noise × (1 − closed_t)
```
- base ~ lognormal (median ₹3k/day, range ₹500–₹20k); festival uplift 1.3–2.5× over 3–10 days; monsoon 0.7–0.95 Jun–Sep
- shocks: sudden drop (−30–70%, 2–8 weeks), slow drift, recovery
- **Overlap on purpose** (so the model can't read a planted signature): genuine distress lowers `unique_payers` too (with noise), and a channel shift lowers ticket size slightly sometimes. The channel-shift reason only ever says "pattern consistent with … (unverified)".
- Seasonal dips must be **visible in pre-loan history** (last year's monsoon), so a good forecaster can expect them — that's what makes future A distinguishable from B.

### 2.4 Archetypes — calibrate to merchant-level default rate ≈ 5–10% (fixed policy)
| Archetype | Start share (tune) | Behaviour |
|---|---|---|
| Stable | ~60% | seasonality only |
| Seasonal-volatile | ~15% | big festival swings, monsoon dips — where flex should help most |
| Genuine decline | ~8% | drop/drift in `true_income` |
| Healthy channel shift | ~6% | `paytm_share` steps down (customers move to PhonePe/GPay); true income flat or up |
| Decline + channel shift | ~4% | both — including stressed merchants moving QR to dodge the sweep (§2.6) |
| Over-leveraged | ~4% | 1–3 other daily-EDI loans; thin margin; structurally can't afford more debt |
| Strategic defaulter | ~3% | income fine, willingness drops |

Tune shares + hazard until fixed-policy default rate lands in 5–10%. Report the realised rate.

> **Build calibration (hour ~6, baseline forecaster, 600 loans, HAZARD_MULT 1):** realised default (DPD ≥ 30) under today's rule + fixed EDI ≈ **10.5%**; by archetype stable ~0%, seasonal ~1%, decline ~50%, decline+shift ~45%, over-leveraged ~25%, strategic 100%, channel shift 0%. Seasonal merchants, Galla limit, fixed → flex: default 5.8% → 2.3%, loss 1.9% → 0.5%, squeeze days 27.7 → 18.4, bounces 19.5 → 13.2. Genuine decline: flex is slightly *worse* (defers into a dying business) — the early warning is what protects there; say so on the slide. Galla's larger limits raise defaults vs today's rule at the same policy, so the underwriting comparison (§7.2) must be read at equal loss rate.
> Realism fixes that made this possible: running costs have a fixed share (rent/wages, 25–45%); the merchant keeps a 4-day cash cushion and the rest goes home; a QR dodge also revokes AutoPay; strategic defaulters move 90% of QR. Deferral cap K raised 10 → 30 EDIs (§5).

### 2.5 Timeline per merchant
- Generate **900 days**. Loan origination **staggered** uniformly over day 300–480 (≥ 300 days of pre-loan history), tenure 365, plus 30–55 days after maturity for outcome measurement.
- Pre-loan history → TimesFM context + limit sizing + conformal calibration.

### 2.6 Behavioural default channel (the causal link — review C2)
Collection model (one, used everywhere):
1. Dues for day T are published at T−1 (meets UPI AutoPay 24 h pre-debit notice).
2. Day T: split settlement sends `min(SWEEP_CAP (50%) × qr_settlement_T, overdue + due_T)` to the lender's account first (D4 — never wipe the day's Paytm float).
3. Remainder attempted via UPI AutoPay variable mandate from `cash_buffer`; if buffer short → bounce, unpaid amount → overdue.
4. Overdue is collected first (FIFO) on later days.

Merchant response (hidden rule):
- `squeeze_day` = cash left after collection < hidden `opex_t`.
- If squeeze days ≥ X in last 14 days → daily hazard of **moving QR to dodge the sweep** (paytm_share steps down) or **closure** rises: `hazard = base × HAZARD_MULT × f(squeeze_days)`.
- Run the backtest at `HAZARD_MULT ∈ {0, 0.5, 1, 2}`. At 0 there's no causal reason flex should win — show that honestly; the slide states the assumption.

### 2.7 Labels
- DPD computed by **FIFO** allocation of payments to oldest dues.
- Primary event: first day **DPD ≥ 30** (SMA-1 entry). Secondary, earlier: **DPD ≥ 7** (≈ 7 missed EDIs, common daily-EDI default trigger).
- Economic delinquency (policy-neutral, for backtest): balance lag behind reference fixed-EDI path ≥ 30 × reference EDI.

TODO
- [x] `P0` Calendar dict (festival dates 2024–2027, monsoon months, month-ends).
- [x] `P0` Generator with hidden/observable split, archetypes, overlap, staggered origination; save two parquet files.
- [x] `P0` Hand-craft **Ramesh** (Hyderabad kirana; targets from §0; no other loans); clean history with last year's monsoon dip visible; **three futures from tenure day ~120**, each dropping Paytm QR ~40%: (A) seasonal dip (true income dips, recovers), (B) genuine decline (true income + payers + ticket fall), (C) healthy channel shift (`paytm_share` falls, true income flat/up, AA credits stable). Plus a "C after AA consent" variant. Fixed seed.
- [x] `P0` Hand-craft one **over-leveraged applicant** (2 other daily-EDI loans, thin margin) that the limit engine declines.
- [x] `P1` AA credits + consent dates for the portfolio.
- [x] `P0` **By hour 10:** prototype ledger + hazard on 50 merchants with Baseline forecaster; confirm flex vs fixed direction on policy-neutral outcomes before scaling.
- [ ] `P1` Sanity plots per archetype; realised default rate printout.

---

## 3. Cash-flow forecasting (`forecast.py`) — `P0`

### 3.1 Baseline forecaster (build first)
- **MA-28 × weekday profile** + month-end/festival multipliers from history; quantiles from empirical residual quantiles (last 90 days).
- Also MA-90 and seasonal-naive for the metrics table.
- Honest expectation: the synthetic income is multiplicative weekday × festival × noise, so MA-28 × weekday is near the generating process and **may match or beat TimesFM**. Don't pitch "beats MA-90" (straw man). Pitch: "TimesFM ≈ best tuned baseline with zero tuning, plus usable quantiles; that's what you want across millions of heterogeneous merchants."

### 3.2 TimesFM 2.5 (zero-shot, no training)
```python
import timesfm, torch
model = timesfm.TimesFM_2p5_200M_torch.from_pretrained(
    "google/timesfm-2.5-200m-pytorch", torch_compile=False)   # torch.compile is slow/fragile on MPS/CPU
# TimesFM picks CUDA or CPU only (timesfm_2p5_torch.py: `if torch.cuda.is_available() ... else cpu`).
# Inputs are moved to `self.model.device` and outputs come back via .cpu().numpy(), so overriding the
# device moves the whole forward pass onto the M4 GPU:
if torch.backends.mps.is_available():
    model.model.device = torch.device("mps")
    model.model.to("mps")
model.compile(timesfm.ForecastConfig(
    max_context=512, max_horizon=128,          # cost scales with max_context (series padded to it); horizon auto-rounds to 128
    per_core_batch_size=128,                   # default is 1 → no batching!
    normalize_inputs=True, use_continuous_quantile_head=True,
    force_flip_invariance=False,               # True doubles compute; safe off for non-negative sales
    infer_is_positive=True,                    # clamps ≥0 only if all inputs ≥0 (true for sales)
    fix_quantile_crossing=True))
point, quant = model.forecast(horizon=30, inputs=series_list)
# quant: (n, 30, 10). index 0 = point head, 1..9 = P10..P90 → P40 = quant[..., 4]
# `point` is the MEDIAN (P50), not the mean.
```
- Facts verified by reviewer against GitHub source / HF card / PyPI: class name, config fields, quantile layout, `forecast_with_covariates` (needs `return_backcast=True` + `timesfm[xreg]`). Run time **not verified** — measure in the spike.
- **Mac GPU (MPS):** not supported out of the box; the device override above is our patch (read from the TimesFM source, not yet run). Set `PYTORCH_ENABLE_MPS_FALLBACK=1` so any op MPS lacks falls back to CPU instead of crashing. In the spike: run the same 128 series on MPS and CPU, check outputs match (max abs diff small) and compare time. Use whichever is faster; CPU is the fallback.
- Memory: 16 GB unified, shared with the OS and the frontend dev server. Start at `per_core_batch_size=128`; drop to 64 if memory pressure shows. Don't run TimesFM and LightGBM training at the same time.
- LightGBM stays on CPU (its GPU build doesn't support Apple GPUs; CPU is fast enough for ~100k rows).
- Why 2.5 not 3.0: 2.5 weights are Apache-2.0 (commercial use OK); 3.0 weights are non-commercial.
- **Covariates:** default = **adjustment layer** (forecast festival-deflated series, multiply back known uplifts). XReg = `P2`: it's linear, adds the same shift to every quantile, treats multiplicative uplift as additive; if used, forecast `log1p(inflow)` and use a **separate compiled model** (`return_backcast=True` makes plain `forecast()` return backcast + forecast — slice `[:, -horizon:]`).

### 3.3 Rolling forecasts (the expensive part)

> **Spike result (measured on the M4, `spike_timesfm.py`):** CPU 9.1 ms/series at batch 128, ctx 512 → full portfolio rolling job (2,000 × 65 origins ≈ 130k series) **≈ 20 min on CPU**. MPS **fails** inside TimesFM (`Cannot convert a MPS Tensor to float64`: the library pads inputs as float64 before moving them to the device), so the device override isn't enough without patching the library. Decision: **run on CPU, whole portfolio**; MPS not needed. Asserts passed: quant shape (n, 30, 10), `point` = median (index 5), no quantile crossing.
- Origins: ~13 pre-loan (every 14 days, for metrics + calibration) + **52 weekly origins during tenure**.
- Size of the job: 2,000 merchants × ~65 origins ≈ 130k series.
- **Decision rule after the spike:** if measured throughput puts all 130k series under ~2 h on MPS, run TimesFM for the **whole portfolio**. Otherwise run it for **500–800 merchants** (incl. Ramesh and all non-stable archetypes) and use Baseline for the rest — say so on the slide.
- Start the TimesFM batch as a **background job at ~hour 6**, as soon as the generator is frozen. Cache to `data/forecasts_timesfm.parquet`.

### 3.4 Calibration — `P1`, one function
Split-conformal shift on **P40 only**, fitted on **pre-loan** rolling-origin residuals per store type, applied to tenure forecasts. Never calibrate on tenure residuals (they feed risk features → leakage). Check: P40 exceedance ≈ 60%, P10–P90 coverage ≈ 80%.

### 3.5 Metrics
Rolling-origin, horizon 30: MAE, RMSE, WAPE, pinball loss at P10/P40/P50/P90, interval coverage. Per archetype. `reports/forecast_metrics.csv` + one chart.

TODO
- [x] `P0` **Hour-1 spike:** `pip install "timesfm[torch]==3.0.2"`, forecast 1 then 128 series, print shapes, apply the MPS device override, **time MPS vs CPU** and compare outputs. Write measured seconds/series and the chosen device here; apply the §3.3 decision rule.
- [x] `P0` `Forecaster` interface + Baseline implementation (hour 2–4).
- [x] `P0` TimesFM implementation of same interface; background rolling job.
- [x] `P0` Metrics table (TimesFM vs MA-28×weekday vs seasonal-naive vs MA-90).
- [x] `P1` Adjustment layer for festivals/month-end.
- [x] `P1` Conformal P40 shift.
- [ ] `P2` XReg covariates; fine-tuning.

---

## 4. Limit engine (`loan.py`) — `P0`

One source of conservatism for the level: **P40**. No stacked worst-month haircut for the flex product.

```
level            = mean(P40 over 30-day forecast) × (annual mean seasonal index / seasonal index of forecast window)
                   # corrects only if the forecast window is a peak/trough month; ≈1 otherwise
collect_capacity = HOLDBACK (20%) × level − bureau_obligations_daily
edi_factor       = r_d / (1 − (1+r_d)^−N)
max_by_holdback  = collect_capacity / edi_factor
affordability    = MARGIN (12%) × (mean_qr / DIGITAL_SHARE_PRIOR[store_type]) − bureau_obligations_daily ≥ EDI(limit)
                   # brief asks for operating costs; margin covers them. Shrink limit until it passes.
stacking         = decline if active_daily_edi_loans ≥ 2, or (bureau obligations + new EDI) > HOLDBACK × level,
                   or inquiries_30d ≥ 3                      # loan-stacking / over-indebtedness check (F2)
limit            = min(max_by_holdback, max_by_affordability, POLICY_CAP = 2 × monthly avg QR, requested)
                   round down to ₹5,000; 0 if bureau < cutoff, vintage < 6 months, or stacking fails
```
- **With AA consent (F3):** replace `mean_qr / DIGITAL_SHARE_PRIOR` with mean AA bank credits — the real total-income number instead of an assumed prior.
- **Today's rule (proxy) for comparison:** `limit_today = min(1.5 × monthly avg QR, requested)` if bureau ≥ cutoff, repaid by fixed daily EDI; no forecast, no stacking check. We don't know Paytm's real rule — label it "assumed proxy". Ramesh: 1.5 × ₹84,000 = ₹1,26,000 → **₹1,25,000**.
- Output: decision (approve / reduce / decline), limit, **binding constraint** in plain words, and today's-rule limit next to it.
- Lender UI: **Approve / Reject / Send to review** buttons on the limit card (brief journey step 5).
- Story: Galla lends **more** where cash flow supports it (Ramesh ₹1.55L vs ₹1.25L) and says **no** where it doesn't (over-leveraged applicant that today's rule would approve).

TODO
- [x] `P0` `edi()`, `limit()`, `limit_today()` with binding-constraint string. Asserts: `edi(200000) ≈ 616.51`; Ramesh Galla limit = ₹1,55,000; today's rule = ₹1,25,000; over-leveraged applicant: Galla declines, today's rule approves.
- [x] `P0` Stacking check from bureau fields.
- [x] `P1` AA-income variant of the affordability check.
- [x] `P1` Sensitivity: limit vs holdback (15/20/25%) and quantile (P30/P40/P50).

---

## 5. Repayment engine (`loan.py`) — `P0`, the core innovation

### 5.1 Contract (what the lender signs; same rule for every borrower in the product)
- Principal P, interest 24% p.a. daily reducing, tenure N days, processing fee; KFS APR computed incl. fee.
- Reference EDI `E_ref = EDI(P, r, N)`; **total repayable `TOTAL = E_ref × N` is fixed at sign-up for both fixed and flex** (D2). Ramesh: ₹477.79 × 365 = **₹1,74,394**.
- Interest follows the reference schedule; flex changes timing only. The lender's cost of bounded deferral (time value) is measured as the NPV gap in §7.1 — it's the price of the feature, shown openly.
- Flex is **opt-in** at sanction; merchant picks fixed daily, flexible daily, or seasonal monthly (`P1`).
- Daily due follows the published **flex rule** below, within floor `0.25 × E_ref` and cap `2 × E_ref` (on the reference EDI, so the disclosed ₹ amounts are exact).
- Max deferral: balance may lag the reference path by at most **K = 30 × E_ref** (about one month of instalments); beyond that, no more deferral and the account goes to lender review.
- **Deferral window closes 60 days before maturity** (w = 1 from then on).
- **Anything unpaid at day N is overdue with normal DPD/SMA treatment. Maturity is never extended.**
- **Shortfall rule (merchant-facing words, D3):** "If today's Paytm money is less than today's due, we take what's there (never more than half), the rest is debited from your bank tomorrow. Nothing extra is added to your total." Missed dues beyond that follow the lender's disclosed penal-charge policy.
- Because the rule is formula-based, pre-agreed at sanction and applied to everyone, it's a product feature — **not** a post-distress concession.

### 5.2 Flex rule (re-plan weekly over the remaining fixed total)
At each weekly re-plan day t (dues for the next 7 days published by T−1):
```
R_t   = TOTAL − paid_t − overdue_t                       # remaining scheduled amount; overdue is collected separately (FIFO)
E_t   = R_t / (N − t)                                    # spread what's left evenly over the remaining days
lag_t = paid_ref_t − paid_t                              # behind the fixed-EDI path, in ₹
L_0   = merchant's P40 level at origination (fixed)
w_d   = clip(P40_d / L_0, 0.25, 2.0)    for each day d in the week
if lag_t ≥ K or N − t ≤ 60:  w_d = max(w_d, 1)           # no more deferral
s_d   = clip(E_t × w_d, 0.25 × E_ref, 2 × E_ref)
```
- Slow days (low w) defer; the next re-plan spreads the larger remainder over fewer days, so E_t rises and good days catch up — **across weeks and months** (monsoon dip → Diwali catch-up).
- Reaches TOTAL by N by construction when the cap isn't binding; deferral bounded by K; no balloon.
- **Channel shift / gaming:** a merchant whose Paytm QR falls (whether customers moved or the merchant moved them) lowers P40 → lowers w → can defer at most K (30 EDIs), then w ≥ 1 and lender review. Because the total is fixed, deferral is interest-free to the merchant — K is what bounds the lender's cost. State this to judges.
- **Total repayable** is the same under every path and printed once in the KFS — answers "flexibility can hide a big final bill" and Gurpreet's "kahin total na badha dein".
- **Prolonged downturn:** once K is reached, Galla stops deferring and routes the account to lender review. Any formal restructuring is the lender's own decision under its policy (asset-classification consequences) — outside Galla's automatic rule.
- **Sustained decline:** flex does not hide it; after K it stops deferring. Ramesh's benefit is the **early warning** (§6), not a lower EDI.
- A shock-triggered re-plan can only change dues from **T+2** (T−1 publication). Show this in the demo.

### 5.3 KFS — one total, plus the shape bounds (analytic, model-free)
KFS shows **one total repayable** (D2). Run the rule on two deterministic income paths to print the bounds of the *schedule shape*: earliest payoff (w = 2 every day) and latest on-time path (w = 0.25 until lag hits K, hold at K until the window closes, then w = 1), and the min/max daily due. Also print the lender's NPV gap at the worst path.

### 5.4 Ledger simulator (one function, three policies)
`simulate(merchant, policy ∈ {"fixed", "flex", "pct_settlement"}, forecaster, hazard_mult) → daily DataFrame`:
due, collected_settlement, collected_autopay, bounce, overdue, dpd, balance, interest, reference_balance, lag, merchant_cash_left, squeeze_day, diverted/closed.
- `pct_settlement` = MCA-style "take X% of each day's settlement" third arm (`P1`, cheap, pre-empts judge Q2).
- `seasonal_monthly` (`P1`): same flex dues summed per month, collected once by AutoPay on a chosen date.
- Same principal for all policies in the backtest (fair comparison); the limit difference is a separate slide.

### 5.5 Invariants (assert-based self-check)
- `F ≤ s_d ≤ C` always; remaining ≥ 0; settlement sweep ≤ 50% of the day's settlement.
- Stable merchants under flex: remaining at N = 0 in ≥ 99% of runs.
- lag ≤ K + 7 × C (one week of slippage) for non-defaulting merchants.
- For every loan that doesn't default: flex total collected = fixed total collected = TOTAL (to the rupee).

TODO
- [x] `P0` `flex_schedule()`, `simulate()` (fixed + flex) + self-check.
- [x] `P0` KFS card: one total + schedule-shape bounds + lender NPV gap.
- [x] `P0` Sweep cap in the collection model.
- [x] `P1` `pct_settlement` and `seasonal_monthly` arms.

---

## 6. Risk model (`risk.py`) — `P0`

### 6.1 Snapshots
Weekly snapshots per merchant during tenure, flex policy ledger. Features use data ≤ t only.
- **Drop** rows after first default; **drop/censor** rows where t + 30 > N.

### 6.2 Label
`y = 1` if first DPD ≥ 30 occurs in (t, t+30]. Secondary model/metric with DPD ≥ 7.
Expected snapshot base rate ~1–2% (not 3–8%) → report base rate next to PR-AUC.

### 6.3 Features (observable only) — grouped into families for reasons
| Family | Features |
|---|---|
| Forecast gap | actual / P40 (7d, 14d); P40 trend vs origination; interval width |
| Forecast error | pinball loss 14d vs prior 28d; days actual < P10 in 14d |
| Income drift | log-inflow slope 28d; 7d/28d ratio; 7d/90d ratio; CUSUM step flag |
| QR behaviour | txn_count, unique_payers, avg_ticket ratios (7d vs 90d); zero days 14d |
| Repayment | DPD; overdue in EDI units; bounces 14d/30d; autopay-share of collections; lag vs reference / K |
| Profile | bureau score, bureau obligations, active daily-EDI loans, inquiries 30d, vintage, store_type, city tier, loan / capacity |
| Total income (AA) `P1` | has_aa_consent; AA credits 28d vs pre-loan; Paytm settlements / AA credits (observed Paytm share) — missing when no consent |

Never features: true_income, digital_share, paytm_share, opex, cash_buffer, archetype, latent_health, willingness.

### 6.4 Training & validation
- LightGBM binary, `scale_pos_weight`; monotone constraints (DPD, overdue, bounces ↑; bureau ↓).
- Split: **merchant-grouped** and **out-of-time** by calendar date (staggered origination makes this a real time split, not a loan-age split), **30-day purge gap** between train and test.
- **Headline metrics on currently-performing snapshots** (DPD = 0 and overdue < 2 EDI) — the real early-warning claim. All-snapshot metrics secondary.
- Metrics: ROC-AUC, PR-AUC (+ base rate), KS, precision/recall/FPR at alert threshold.
- **Lead time:** days from the first alert in the 90 days before default that **stays High for ≥ 2 consecutive snapshots** to the default date. Always paired with **alert volume** (alerts per 100 merchants per month).
- **Rule baseline at the same alert volume** (e.g. "overdue ≥ k EDI" with k tuned to match volume). Model must win on lead time at equal volume.
- If AUC > 0.97 on performing snapshots, the world is too easy — add noise/overlap.

### 6.5 Score & bands
- Score 0–100 = percentile of raw score against a **frozen reference distribution** (OOT test scores), so a portfolio-wide shock *does* raise scores and Ramesh's shocked score is well-defined. Label it "risk score, not probability".
- Bands: Low < 40 · Medium 40–69 · High ≥ 70, thresholds chosen for a target alert rate (config).
- Dashboard shows the **band + top reasons**, number small.

### 6.6 Explanations
- `shap.TreeExplainer` → **sum SHAP by feature family** → top-2/3 families → phrase from each family's leading feature:
  - Income drift → "Paytm QR income down 45% vs 90-day average"
  - QR behaviour → "Fewer customers paying via Paytm, ticket size steady — pattern consistent with a switch to another QR (not confirmed)"
  - Repayment → "Shortfall equal to 6 days of instalments; 3 auto-debit bounces in 14 days"
- Family aggregation stops reasons flickering week to week across correlated drift features.

### 6.7 Signal type (F6) — rule layer on top of the score, so the lender knows *what kind* of change it is
Evaluated whenever Paytm QR income is ≥ 25% below its 90-day level:
| Signal type | Rule (observable data only) | Typical band |
|---|---|---|
| **Expected seasonal dip** | actual inflow within the forecast's P10–P90 band (the forecaster expected it from last year) and no repayment stress | Low — no alert |
| **Channel shift (unverified)** | inflow below P10, `unique_payers` down, `avg_ticket` steady (±10%), repayments still met (incl. AutoPay fallback) | Medium — request AA consent |
| **Income decline** | inflow below P10 and ticket size and/or repayment stress also deteriorating, or AA credits falling | Medium/High — review |
| **Resolved by AA** | AA credits consented and stable (within 10% of pre-loan level) | back to Low; note "total income stable; Paytm share fell" |

- Rules are deliberately simple, tunable in `config.py`, and evaluated on the synthetic portfolio: report a confusion matrix of signal type vs hidden archetype (truth used **only** for evaluation).
- `P1`: if rules confuse A/B/C badly, train a small multiclass LightGBM on archetype labels instead (labels from hidden truth are fine for training; in real life they'd come from AA-verified reviews).
- Wording: channel shift is **never** called diversion or misconduct in the UI.

### 6.8 Actions (lender decides; no concessions on the score)
| Band | Recommended action |
|---|---|
| Medium | watchlist, re-forecast, in-app nudge; if *Channel shift* → request AA consent |
| High | alert lender, assign human review, request AA consent, outreach, monitoring |

**Lender action queue (F7):** all Medium/High merchants ranked by score, with signal type, top reason, days since alert and owner. KPI shown: alerts per 100 merchants per month (monitoring workload).
**AA consent flow (demo):** "Request AA consent" → (simulated) merchant approves → AA credits unmasked → features, signal type and band recompute from the precomputed "after consent" bundle.

No step-down / relief **because of** a high score — that's likely a restructuring concession (asset-classification consequences; confirm with lender legal). The only "adjustment within contract" is the flex rule itself, which already runs for everyone.

TODO
- [x] `P0` Snapshot builder + labels (FIFO DPD) + LightGBM; save model.
- [x] `P0` Metrics on performing snapshots; lead time + alert volume; rule baseline at equal volume.
- [x] `P0` Frozen reference distribution → 0–100 score + bands.
- [x] `P0` Family-SHAP reason strings for any (merchant, date).
- [x] `P0` Signal-type rules + confusion matrix vs hidden archetype; Ramesh futures A/B/C land on Seasonal / Decline / Channel shift.
- [x] `P0` Action queue data (ranked Medium/High list) + AA-consent recompute for Ramesh C.
- [x] `P1` Ablation: TimesFM-derived features vs Baseline-derived features (shows *TimesFM* helps, not just "forecasts help").
- [x] `P2` Fairness by city tier / store_type; PD calibration.

---

## 7. Portfolio backtest + business impact (`backtest.py`) — `P0` (the evidence slides)

### 7.1 Repayment policy comparison (F4/F5)
Same merchants, same true-income paths, same principal; policies fixed daily EDI (today) / Galla flex (/ pct_settlement `P1`, monthly EMI `P2`); `HAZARD_MULT ∈ {0, 0.5, 1, 2}`.

**Policy-neutral outcomes (headline):**
1. Unpaid balance at N + 30 and N + 90 (loss proxy).
2. Economic delinquency: lag behind reference path ≥ 30 × E_ref.
3. NPV of collections at the contract rate.
4. Merchant stress days: due > 30% of that day's inflow; squeeze days (cash left < opex).
5. **Bounces and bounce charges avoided**; collection calls avoided (D11).
6. **Lender NPV gap** of flex vs fixed (the time-value cost of "same total", D2).

**Operational view (labelled as such):** DPD ≥ 30 / DPD ≥ 7 rates vs each policy's own schedule.

Breakdown by archetype: flex should help seasonal-volatile most; declining, over-leveraged and strategic-default merchants should **not** be helped by flex — the limit engine and risk model handle those. Healthy channel shift: show it's **not** flagged High.
Early warning: % of defaults flagged High ≥ 14 days before, at stated alert volume.

### 7.2 Underwriting comparison (F2 → "more disbursement at equal risk")
All 2,000 merchants are applicants. Two underwriting regimes on the same pool:
| | Today (assumed proxy) | Galla |
|---|---|---|
| Limit | 1.5 × monthly avg QR, bureau cutoff | §4 (forecast, holdback, margin, stacking) |
| Repayment | fixed daily EDI | flex rule |
| Monitoring | DPD-based | early warning + signal type |

Report: approval rate, ₹ disbursed, loss rate (loss proxy / disbursed), clean completions, DLG-borne loss. Headline: **disbursement at equal or lower loss rate**. Synthetic data lets us simulate outcomes for merchants today's rule rejects (no reject-inference problem) — say so; it's a strength of the simulator and a limit of the evidence.

### 7.3 Paytm business KPIs (F8)
| KPI | Definition |
|---|---|
| Disbursement uplift | Galla ₹ disbursed − today ₹ disbursed, at loss rate ≤ today |
| Loss / DLG exposure | loss proxy; DLG-borne share = min(loss, DLG_CAP × disbursed) — cap 5% of portfolio (RBI DL Directions para 23) |
| Clean completions | % loans repaid with no DPD ≥ 30 → repeat-eligible merchants |
| Monitoring workload | alerts per 100 merchants per month; % of defaults flagged ≥ 14 days early |
| Merchant experience | bounces and collection calls avoided; stress days (proxy for the embarrassment and squeeze the personas described) |
| **Risk-adjusted contribution per loan** | sourcing fee × disbursed + collection fee × collected − DLG-borne loss − review cost × alerts − tech cost, ÷ loans |

Fee and cost inputs live in `config.py` as **hypothetical placeholders** (and on the UI assumptions panel), never presented as Paytm's real economics.
Scale-up slide: apply per-loan contribution to the illustrative 1-lakh-merchant pilot (conversion 20% → 25%, ₹50k average → +₹25 Cr disbursement), with every assumption listed.

Slide caveat: "Synthetic portfolio with assumed behaviour and fee placeholders. Illustrates the mechanism, not real-world performance."

TODO
- [x] `P0` Policy comparison table + charts (loss proxy by archetype; stress days; hazard sensitivity).
- [x] `P0` Underwriting comparison (today's proxy vs Galla) on the full applicant pool.
- [x] `P0` Business KPI table incl. contribution per loan → `portfolio.json`.
- [x] `P2` Multi-seed (5 seeds, mean ± sd); monthly-EMI arm.

---

## 8. Lender dashboard — React + Material UI frontend, FastAPI backend — `P0`

### 8.1 Stack
- `frontend/`: **Vite + React + TypeScript**, `@mui/material`, `@emotion/react`, `@emotion/styled`, `@mui/icons-material`, `@mui/x-charts` (charts), `@mui/x-data-grid` (portfolio table), `@mui/lab` (Timeline for early warning). Free community packages only. One chart library — no Recharts/Plotly alongside.
- Font: **Inter** via `@fontsource/inter` (bundled, works offline on stage).
- Dev: Vite on :5173 proxies `/api` to FastAPI on :8000.
- **Demo: one process.** `npm run build`, and FastAPI serves `frontend/dist` as static files. No Wi-Fi or Node dev server needed on stage.

### 8.2 Paytm theme (MUI `createTheme`, single file `frontend/src/theme.ts`)
| Token | Value | Use |
|---|---|---|
| `primary.main` | **#00BAF2** (Paytm sky blue) | buttons, active tabs, slider, forecast line |
| `secondary.main` | **#002E6E** (Paytm navy) | app bar text, headings, KPI numbers, flex-schedule bars |
| `background.default` | #F5F7FA | page |
| `background.paper` | #FFFFFF | cards |
| `text.primary` / `text.secondary` | #002E6E / #5A6B85 | |
| `success` / `warning` / `error` | #12B76A / #F79009 / #F04438 | Low / Medium / High risk band chips |
| Shape | `borderRadius: 12`; cards `elevation 0` + 1 px #E4E9F2 border | flat, clean Paytm-app look |
| Typography | Inter; weights 400/600/700; numbers use tabular figures | KPI tiles readable from the back of the room |

- Colours are Paytm's commonly cited brand values; the logo's own colours sample very close (#011F62 navy, #01A3FE blue), so logo and theme match. If the hackathon kit includes a Paytm brand guide, swap in its exact hex values — one file.
- Chart palette: forecast fan = sky-blue bands (P10–P90 at 15% opacity, P40–P60 at 30%), actual = navy line, **fixed schedule = grey #98A2B3**, **flex (Galla) = navy**, settlement = sky blue.
- Risk band is never colour-only: chip shows the word (Low/Medium/High) + icon, for accessibility and projector washout.
- Branding: app is **Galla Credit** (our logo). Paytm theme colours only; don't put Paytm's own logo in the app. Footer chip: "Prototype · synthetic data".

### 8.3 Logo
- Source: `logo.png` (1774×887, white background, no transparency, wide margins).
- `P0` Make `frontend/public/logo.png`: trim whitespace, make white transparent (small PIL script, so it sits on any background).
- `P1` `frontend/public/favicon.png`: crop the "G" mark (navy G + blue tail) to a square.
- Placement: white `AppBar` (navy logo would vanish on a navy bar) with logo at ~36 px height left; title "Lender Console" in navy; future controls on the right. Logo also on the merchant in-app card mock and the deck title slide.

### 8.4 API (FastAPI, `api.py`) — contract frozen at hour 2 with mock JSON so frontend and backend build in parallel
| Endpoint | Returns |
|---|---|
| `GET /api/merchants` | list: id, name, city, store type, loan, band, score, DPD |
| `GET /api/merchants/{id}?scenario=base\|seasonal\|decline\|switch\|switch_aa` | one bundle: profile, limit decision + binding constraint + today's-rule limit, KFS, history, forecast quantiles, fixed + flex ledgers (daily), risk score/band/reasons/signal type per day, alert events, AA credits (if consented) |
| `GET /api/queue` | lender action queue: Medium/High merchants ranked, signal type, top reason, owner |
| `POST /api/merchants/{id}/aa-consent` | demo: marks consent, returns the `switch_aa` bundle |
| `GET /api/portfolio` | backtest tables, risk metrics, lead-time histogram, forecast metrics |
| `POST /api/merchants/{id}/decision` | body `{approve\|reject\|review}`; kept in memory |
| `POST /api/merchants/{id}/simulate` | `P1` live encore: `{drop_pct, paytm_share_drop_pct, start_day}` → same bundle shape |

The bundle holds **every day** of the loan, so the time scrubber filters in the browser — no server call per slider move.

### 8.5 Screens (MUI components)
Navigation: left `Drawer` with four pages — **Applications**, **Action queue**, **Merchant**, **Business impact**.
- **Applications** (F2, `P0`): new applicants with requested vs Galla vs today's-rule limit and decision chip (Approve / Reduce / Decline + reason). Rows: Ramesh (reduce ₹2L → ₹1.55L, today ₹1.25L) and the over-leveraged applicant (Galla declines: loan stacking; today approves).
- **Action queue** (F7, `P0`): `DataGrid` of Medium/High merchants — band chip, score, **signal type chip**, top reason, days since alert, owner; KPI tiles (book size, % High, alerts per 100 merchants). Row → Merchant page.
- **Merchant page**, header: logo bar · merchant name · future `ToggleButtonGroup` (**Base / A Seasonal dip / B Decline / C QR switch**) · day `Slider` + play `IconButton` · "Today vs Galla" `Switch`.
- **Business impact** (F8): KPI tiles + underwriting comparison + policy comparison charts (`P0`); assumptions panel with fee/cost `TextField`s recomputing contribution per loan live in the browser (`P1`).
- Merchant page sections (cards in a `Grid`):

Four sections from the brief:
1. **Merchant overview** — profile; limit card (requested ₹2L → recommended ₹1.55L, binding constraint, today's rule would give ₹1.25L); **Approve / Reject / Review** buttons; KFS card (APR, E, floor, cap, K, **one total repayable ₹1,74,394**, sweep cap, "unpaid at maturity = overdue").
2. **Cash-flow forecast** — 180d history + 30d P10/P40/P50/P90 fan; festival markers.
3. **Repayment comparison** — fixed vs flex dues over settlement; **merchant cash left after repayment** on bad days (fixed takes ~80% of a ₹600 day); balance vs reference path; next 7 days' published dues (what the merchant sees, T−1).
4. **Risk monitoring** — band + score over time, **signal type chip**, top family reasons, early-warning timeline, recommended action; **Request AA consent** button → total-income chart (AA credits vs Paytm QR) appears and band recomputes (future C).
5. **Merchant view** (`P1`) — phone-frame `Card` mocks: in-app card (dues, why, shortfall rule, 3-month schedule), SMS, AA consent screen (§9). No Soundbox.

MUI mapping:
| Section | Components |
|---|---|
| Overview | `Card` KPI tiles (limit, EDI, today's due, band); limit `Card` with `Button`s Approve (primary) / Reject (outlined error) / Review (outlined); KFS in a `Table` inside an `Accordion` |
| Forecast | `LineChart` with stacked `area` series for the P10–P90 / P40–P60 bands + navy actual line; festival `ChartsReferenceLine` markers |
| Repayment | `BarChart` fixed vs flex dues + settlement line; second `LineChart` balance vs reference path; `Chip`s "Cash left today: ₹X" for both policies; next-7-days `Table` |
| Risk | score `LineChart` with band thresholds as reference lines; reason `List` with family icons; `@mui/lab` `Timeline` (Normal → Medium → High → Lender notified → Merchant informed), steps reveal as the day slider passes them; `Alert` severity=error when High, with "Request AA consent" / "Assign reviewer" buttons |
| Side-by-side | `Switch` splits the Repayment + Risk cards into two columns "Today (fixed daily EDI)" / "Galla Credit" sharing the same day slider |
| Total income | `LineChart` AA credits vs Paytm QR (shown only after consent); `Chip` "Total income stable · Paytm share fell" |

Fan chart note: MUI X Charts has no native band series; build it as stacked areas (transparent lower series + visible band on top). Prove this in the hour-2 mock — if it fights back, draw the band as an SVG `path` inside the chart via a custom layer, don't switch libraries.

Demo controls:
- **Three futures, precomputed** (A seasonal dip / B decline / C QR switch, + C after AA consent) — primary path, instant. Demo order: Applications (₹2L → ₹1.55L; stacked applicant declined) → Merchant base → A → B → C → AA consent → Business impact.
- **Time scrubber** (day slider + "play") so Day 1 → 7 → 12 → 14 → 15 actually animates.
- **Side-by-side "Today vs Galla"** — the message differs per future: A = merchant cash left and no bounces; B = time ("Today: first missed EDI day 19, found at 30 DPD day 49. Galla: High day 12, review day 14, before any missed payment"); C = no false alarm, AA clears it. Numbers come from the precomputed runs, never typed.
- Live re-compute for a custom shock = **optional encore** (`POST /simulate`); TimesFM warmed up on the M4 GPU at API start, so one series should be ~seconds; on any error or > 10 s the UI falls back to the nearest precomputed future with a `Snackbar`.
- Projector check: run the built app at 1920×1080 and 1366×768; fonts ≥ 14 px, KPI numbers ≥ 28 px.

TODO
- [x] `P0` Hour 0–2: `npm create vite` (react-ts), install MUI packages + `@fontsource/inter`, `theme.ts` (Paytm tokens), app shell with logo `AppBar`.
- [x] `P0` Hour 2: freeze API contract as TypeScript types + `mock/ramesh_base.json`; frontend builds against the mock until `export.py` is ready.
- [x] `P0` Trimmed transparent `frontend/public/logo.png`.
- [x] `P0` `export.py` → `data/api/*.json`; `api.py` serving bundles + decisions + built frontend.
- [x] `P0` Merchant page: Overview (limit card + Approve/Reject/Review), Forecast fan, Repayment, Risk with Timeline + signal type.
- [x] `P0` Future toggle (A/B/C), day slider + play, Today vs Galla switch.
- [x] `P0` AA consent button + total-income chart (future C).
- [x] `P0` Applications page; Action queue page.
- [x] `P0` Business impact page: KPI tiles + comparison charts.
- [x] `P0` Production build served by FastAPI; rehearse from that, not the dev server.
- [x] `P1` Assumptions panel (live contribution-per-loan calculator).
- [x] `P1` Merchant view (in-app card, SMS, AA consent screen); live encore.
- [x] `P1` Favicon from the "G" mark.

---

## 9. Merchant communication — private channels only — `P1`

Changed in v5: **no loan messages on the Soundbox.** All 8 simulated merchants found even the neutral "important update" line embarrassing, because customers, staff and neighbours hear it and assume trouble (interviews/SYNTHESIS.md, D1). This also removes TTS work.

- **In-app card** (phone-frame mock in the Merchant view): this week's dues, why they changed in one line, the shortfall rule in plain words (D3), the next 3 months of expected dues by week (D5), help line. Logo on top. Hindi + English text.
- **SMS mock** shown beside it: "Galla: Kal ka bhugtan ₹312 (minimum ₹119, maximum ₹956). Kul rashi wahi: ₹1,74,394. Details Paytm app mein." ("Tomorrow's payment ₹312… Total unchanged: ₹1,74,394.") Amounts come from the bundle.
- **AA consent screen mock** (F10): who asks, what's shared (sales credits only), for how long (one-time, 30 days), revoke button, "never used to penalise you".
- **Outreach script** for the lender's "Contact merchant" action (D9): opens with help ("we noticed sales are slower — here are your options"), offers the AA check, never a recovery tone; app/SMS first, call only by appointment.
- Timing rule (config): messages 8am–7pm only.

TODO
- [x] `P1` In-app card + SMS mock + AA consent screen in the Merchant view.
- [x] `P2` Telugu text.

---

## 10. Deck: positioning, evidence, competition, business, compliance — `P0` for slides 1–4, `P1` for the rest

Say "designed for", never "compliant". Verified items cite RBI; unverified marked.

| Point | Status |
|---|---|
| Lender (bank/NBFC) underwrites, sanctions limit + schedule rule; Paytm = LSP decision support; human review for High | design |
| Repayment goes directly to the RE's account; no LSP pool/pass-through (DL Directions 2025, para 9) | confirmed |
| Collection = split settlement into the lender's account + variable UPI AutoPay fallback. Paytm being both PA and LSP is a grey zone under para 9 → **to validate with lender legal** | to validate |
| UPI AutoPay: variable amount up to customer-set max; pre-debit notice ≥ 24 h; no extra auth ≤ ₹15,000 (E-mandate framework 2026). Daily frequency for UPI not verified | partly confirmed |
| KFS with APR incl. fees + amortisation schedule (flex rule + one fixed total repayable) | confirmed requirement |
| Cooling-off (para 10), grievance officer (para 11) | confirmed |
| No penal interest; penal charges disclosed in KFS (Aug 2023 circular) | confirmed |
| Flex rule = pre-agreed product feature; no score-triggered relief (restructuring risk) | to validate |
| Channel shift: only "pattern consistent with … (unverified)"; AA consent + human review; no action on signal alone; never framed as misconduct or as a push for QR exclusivity | design |
| Model card: data, labels, metrics, limits, synthetic caveat | design |

Slide order (≈ 8 slides + live demo):
1. **Title + positioning** — logo; "AI-powered Merchant Credit Intelligence Platform for Paytm and its lending partners".
2. **Problem** — revised problem statement; Ramesh's week; "Paytm sees part of the income".
3. **Evidence** — RBI cash-flow lending; IIM-B diaries; Kirana Club multi-QR survey; Reddit labelled as anecdotes; **simulated merchant personas (AI role-play), clearly labelled**, used for 2–3 quotes that explain design decisions ("Nobody told me" → shortfall rule; "kahin total na badha dein" → same total). Any real shopkeeper quotes from the 48 h go first.
4. **What exists and what we add** — Paytm daily-EDI loans (baseline), BharatPe, PhonePe, GST Sahay → our edge: sizing that can say no, flex inside the contract, early warning that tells seasonal / decline / channel shift apart.
5. **Live demo** (§8 demo order).
6. **Results** — underwriting comparison + policy comparison + early-warning metrics, all labelled synthetic.
7. **Business value to Paytm** — KPI table, contribution per loan, DLG exposure (cap 5%, para 23), repeat-eligible completions, illustrative 1-lakh pilot (+₹25 Cr disbursement, *not* revenue); Paytm figures only after checking the Q2 FY27 release.
8. **Responsible by design** — compliance table above; "designed for", not "compliant".
9. **Pilot ask** — what we'd need from Paytm: anonymised QR + repayment history for one city, one partner NBFC, 3-month shadow-mode pilot (Galla scores, no decisions), success = KPI table.

TODO
- [ ] `P0` Slides 1–4 drafted by hour 16 (story first, then build to it).
- [ ] `P1` `reports/model_card.md`; slides 6–9 from backtest numbers; verify every Paytm figure against the source.

---

## 11. Timeline (48 h; compress proportionally)

**Before the hackathon (if there's any lead time):** confirm Paytm figures against the Q2 FY27 release, `pip install` + download TimesFM weights, scaffold the frontend repo. Simulated persona interviews are done ([interviews/SYNTHESIS.md](interviews/SYNTHESIS.md)); 2–3 real shopkeeper conversations remain optional.

| Hours | Track A (data/ledger/risk) | Track B (forecast/loan/API) | Track C (frontend) | Track D (product/story — 4th person, else C's owner from hour 30) |
|---|---|---|---|---|
| 0–2 | `config.py`, calendar, generator skeleton | **TimesFM spike: MPS vs CPU**, decide coverage (§3.3) | Vite + MUI scaffold, `theme.ts`, logo, app shell + Drawer; **freeze API contract + mock JSON** | Storyboard the demo order; slide 1–2 text |
| 2–6 | Generator: archetypes, AA credits, bureau stacking fields, **Ramesh futures A/B/C**, over-leveraged applicant | Forecaster interface + Baseline; metrics code | Merchant page on mock: KPI tiles, forecast fan (prove band) | Evidence slide (personas labelled simulated); competitor slide; merchant-facing copy (shortfall rule, SMS, consent, decline reasons) |
| 6–10 | Ledger (fixed/flex) + hazard on **50 merchants** → confirm direction | **Start TimesFM batch on MPS**; limit engine + stacking + today's-rule proxy; flex rule + invariants | Applications page; limit card; KFS; repayment charts | Slides 1–4 done by hour 16 |
| 10–16 | Scale ledger; FIFO DPD labels; snapshots | `export.py` + `api.py` (bundles, queue, AA consent); adjustment layer; conformal P40 | Swap mock for API; future toggle; day slider + play | Demo script v1 |
| 16–24 | LightGBM (Baseline features), performing-snapshot metrics, lead time, rule baseline; **signal-type rules** | Swap in TimesFM forecasts; forecast metrics | Risk card + Timeline + signal chip; Today vs Galla switch; AA consent + total-income chart | Business slide skeleton (KPI table, assumptions) |
| 24–30 | Retrain with TimesFM features; family SHAP; signal-type confusion matrix; ablation | **Backtest: policy + underwriting comparison + business KPIs** → `portfolio.json` | Action queue page; Business impact page | Fill results + business slides from `portfolio.json` |
| 30–38 | Model card; fix surprises | Bug fixes; re-export bundles; live encore endpoint | Production build via FastAPI; projector check; merchant view: in-app card, SMS, consent screen (`P1`) | Compliance + pilot-ask slides; rehearsal #1 |
| 38–46 | **Freeze**; precompute all demo state | Freeze | Freeze | Rehearsal #2–3; **record backup video** |
| 46–48 | Buffer | Buffer | Buffer | Buffer |

- Frontend is the biggest single chunk: Track C is one full-time person from hour 0; the frozen API contract + mock JSON lets them start before any model exists.
- With 2 people: A+B merged; C+D merged (deck work starts hour 30). With 3: D merged into C.
- If TimesFM batch is late at hour 24: risk model + backtest stay on Baseline for the portfolio; TimesFM shown for Ramesh + 500 merchants. Pipeline never blocks on TimesFM.
- Only one TimesFM/LightGBM job at a time on the Mac (16 GB shared memory).
- **Cut order if behind:** merchant view mocks → assumptions panel → live encore → pct_settlement arm → Action queue page (keep queue as a table on Business impact). Never cut: futures A/B/C, AA consent beat, underwriting comparison.

---

## 12. Master TODO checklist

### P0 — demo-critical
Product & story
- [ ] Positioning, revised problem statement, demo order agreed by the team (hour 0)
- [x] Simulated merchant-persona interviews (8) + synthesis → decisions D1–D11
- [x] Merchant-facing copy: shortfall rule, decline reasons, SMS, AA consent text
- [ ] Slides 1–4 (title, problem, evidence, what exists vs what we add)

Data & models
- [x] `config.py` + `print_demo_numbers()` (EDI ₹616.51 @ ₹2L; Ramesh Galla ₹1.55L / today ₹1.25L / EDI ₹478 / floor ₹119 / cap ₹956)
- [x] TimesFM spike: pinned install, shapes, MPS device override, MPS vs CPU timing + output match
- [x] Generator: hidden vs observable, overlap, staggered origination, 900 days, AA credits (masked), bureau stacking fields
- [x] Ramesh futures A (seasonal) / B (decline) / C (QR switch) + C-after-AA; over-leveraged applicant
- [x] Collection model (split settlement + AutoPay fallback, T−1 dues) + behavioural hazard
- [x] Ledger prototype on 50 merchants by hour 10 (direction check)
- [x] Forecaster interface + Baseline; TimesFM background batch from hour ~6
- [x] Forecast metrics table (honest vs MA-28 × weekday)
- [x] Limit engine (P40, margin check, bureau obligations, stacking check, binding constraint) + today's-rule proxy
- [x] Flex rule (weekly re-plan over fixed TOTAL, K, window close, no extension, opt-in) + sweep cap + invariants + KFS (one total)
- [x] Snapshots, FIFO-DPD labels, censoring, grouped OOT split with purge
- [x] LightGBM metrics on performing snapshots; lead time + alert volume; rule baseline at equal volume
- [x] Frozen-reference score + bands; family-SHAP reasons
- [x] Signal-type rules + confusion matrix; Ramesh A/B/C classified correctly
- [x] Backtest: policy comparison (hazard sweep) + underwriting comparison + business KPIs incl. contribution per loan

App
- [x] Frontend scaffold: Vite + React + TS + MUI, Paytm `theme.ts`, trimmed transparent logo in `AppBar`, Drawer nav
- [x] API contract + mock JSON at hour 2; `export.py` bundles; `api.py` (bundles, queue, AA consent, decisions, built frontend)
- [x] Applications page (Galla vs today's rule, decline beat)
- [x] Merchant page: overview, forecast fan, repayment, risk + signal type, future toggle, day slider + play, Today vs Galla switch, AA consent + total-income chart
- [x] Action queue page; Business impact page (KPI tiles + comparison charts)
- [ ] Production build served by FastAPI, projector check
- [ ] Backup video

### P1 — convincing
- [x] Adjustment layer for festivals; conformal P40
- [x] AA features in the risk model (portfolio consent); AA-income affordability variant
- [x] `pct_settlement` arm; TimesFM-vs-Baseline feature ablation
- [x] Assumptions panel (live contribution per loan); live encore
- [x] Merchant view: in-app card + 3-month schedule, SMS mock, AA consent screen; favicon
- [x] `seasonal_monthly` plan arm
- [x] Limit sensitivity table
- [ ] Slides 6–9 (results, business value, responsible by design, pilot ask); model card; Paytm figures verified

### P2 — nice to have
- [ ] Multiclass signal-type model (if rules confuse A/B/C)
- [ ] XReg covariates (separate model, log1p); TimesFM fine-tuning
- [x] Monthly-EMI arm; multi-seed backtest; PD calibration; fairness check
- [ ] Real weather; Telugu merchant copy

---

## 13. Risks & mitigations

| Risk | Mitigation |
|---|---|
| Live shock path slow/fails on stage (biggest demo risk) | Precomputed futures are the default; live = encore on the M4 GPU with warm-up at API start; 10 s timeout → precomputed future; backup video |
| MPS device override fails or gives different numbers | Spike compares MPS vs CPU outputs in hour 1; `PYTORCH_ENABLE_MPS_FALLBACK=1`; CPU fallback + 500–800 merchant coverage |
| React + MUI frontend takes longer than Streamlit would have | Dedicated frontend owner from hour 0; API contract + mock JSON at hour 2; precomputed bundles so UI never waits on models; follow the §11 cut order |
| MUI X Charts fan band awkward | Prove in hour-2 mock; custom SVG layer fallback; no second chart library |
| Stage laptop/network issues | Built frontend served by FastAPI, fonts bundled, no CDN calls; one command to start |
| Flex doesn't beat fixed, or wins only by definition | Policy-neutral outcomes; behavioural hazard designed by hour 8; 50-merchant check by hour 10; report hazard = 0 honestly |
| TimesFM slow (batch size 1, compile, flip, context) | `per_core_batch_size=128`, `torch_compile=False`, flip off, ctx 512, MPS; coverage per §3.3 decision rule; measure in spike |
| `return_backcast` silently changes outputs | XReg only in a separate model; slice `[:, -horizon:]` |
| TimesFM ≈ or < MA-28 × weekday | Report honestly; pitch zero-shot robustness + quantiles |
| Risk model trivially perfect | Overlap in signatures, strategic defaulters, performing-snapshot metrics, equal-volume rule baseline |
| Judges: "flex = pay less / gameable" | Same total, K cap, window close, no extension, sweep cap |
| Merchants distrust flex ("they'll raise the total") | Same total guaranteed and printed in every message; opt-in; fixed remains default |
| Simulated interviews mistaken for real evidence | Labelled "simulated personas (AI role-play)" everywhere; used to explain design, not to prove demand |
| Judges: compliance | "Designed for"; table with confirmed vs to-validate |
| Signal-type rules mislabel futures A/B/C | Tune on the synthetic portfolio with the confusion matrix; Ramesh's futures are fixed seeds checked by an assert; multiclass model as `P2` fallback |
| Pitch sounds like "AI for AI's sake" | Lead with positioning, problem, evidence and the lender outcome; model names only on the architecture slide |
| "Paytm already does daily EDI — what's new?" | Slide 4: baseline = Paytm's current product; our additions listed explicitly |
| Problem not validated with real merchants | Interviews before/during the hackathon; say how many and what they said, including disagreement (e.g. preference for monthly) |
| Unverified Paytm figures on a slide | Every figure checked against the Q2 FY27 release or removed |

---

## 14. Top judge questions + answers

1. **"Isn't flex just paying less? Who absorbs the shortfall?"** No: the total repayable is fixed at sign-up and identical to the fixed-EDI loan; each week the remaining total is spread over the remaining days, so slow days are made up on busy ones. Deferral is capped at 30 EDIs and closes 60 days before maturity; anything unpaid at maturity is overdue normally. Rate, maturity, floor, cap and the one total are in the KFS. Backtest shows balance at maturity and NPV of collections, not just arrears.
2. **"Why TimesFM? Just take 15% of settlement like an MCA."** We benchmarked that arm. A forward view is needed to size the limit, to publish dues a day ahead for AutoPay's 24 h notice, and the forecast-vs-actual gap is a top early-warning signal.
3. **"Switch or decline? Can merchants game flex by moving to PhonePe?"** We flag "Channel shift (unverified)", request AA consent and route to human review — never a penalty; in the demo, AA shows total income stable and the alert clears. Moving QR buys at most 30 EDIs of deferral (with interest), then deferral stops and the lender is alerted.
4. **"Synthetic data — AUC means nothing?"** True for absolute numbers. Labels come from a ledger driven by hidden truth, features are only Paytm-observable, metrics are on currently-performing accounts with a grouped out-of-time split and an equal-volume rule baseline. We demonstrate mechanism and lead time, plus a pipeline ready to retrain on real repayment history.
5. **"RBI-compliant? Where does money flow?"** Lender underwrites and receives repayments directly (DL Directions 2025 para 9); Paytm is the LSP; KFS with APR + flex rule; no penal interest; split settlement + variable AutoPay with 24 h notice. Exact structure to validate with lender legal — "designed for", not "certified".
6. **"Why TimesFM 2.5, not 3.0?"** 2.5 weights are Apache-2.0 (commercial use); 3.0 weights are non-commercial.
7. **"Paytm already gives daily-EDI loans to 7 lakh+ merchants. What's new?"** That product is our baseline. We add sizing that lends more where cash flow supports it and declines stacked borrowers, repayment flex inside the contract, and early warning that separates a seasonal dip, a real decline and a switch to another QR.
8. **"Why would Paytm pay for this?"** More disbursement at equal loss rate (sourcing fees), lower DLG-borne losses, more clean completions → repeat borrowers (already 50%+ of disbursement), less manual monitoring per merchant. North star: risk-adjusted contribution per loan. Our numbers are synthetic; the pilot ask is a 3-month shadow-mode test on real data.
9. **"Do merchants even want variable daily repayments? Microfinance borrowers prefer monthly."** Probably not all of them — in our simulated personas about half preferred monthly (lumpy, high-ticket businesses) and one steady merchant wanted to keep fixed daily. So flex is opt-in, fixed stays default, and the same rule offers a seasonal monthly plan. The pilot measures real uptake.
11. **"Did you talk to real merchants?"** Be straight: we ran 8 AI-simulated merchant personas to stress-test the design (labelled as such) [+ N real conversations if done]. They changed the product: no Soundbox loan messages, same-total guarantee, sweep cap, written shortfall rule. Real merchant research is the first pilot step.
12. **"If flex is interest-free deferral, who pays?"** The lender, a bounded time-value cost (K = 30 EDIs max) shown as the NPV gap in our backtest — weighed against fewer bounces, fewer defaults and lower DLG losses.
10. **"Won't flexibility just hide over-indebtedness?"** No: the limit engine checks total obligations and declines stacked borrowers; deferral is capped; prolonged downturns go to lender review, not automatic relief.

---

## Changes from review (v1 → v2)

| Review item | Where fixed |
|---|---|
| C1 circular "flex reduces defaults" | §7 policy-neutral outcomes; DPD kept as operational view |
| C2 ledgers disagree, no default channel | §2.6 single collection model + behavioural hazard + sensitivity |
| C3 Ramesh limit contradicts formula | §0, §4: P40 only, no stacked haircut; policy cap 2×; ₹1.55L binding = holdback; fixed-product ₹1.05L as pitch (v4: replaced by today's-rule proxy ₹1.25L, §4) |
| C4 maturity not guaranteed | §5: weekly re-amortisation, K cap, window close, no extension, analytic KFS |
| C5 timeline dependency, 52 origins | §1 pluggable forecaster; §3.3 52 weekly origins, background job hour 6, 500–800 merchants; §11 reordered |
| C6 TimesFM config traps | §3.2 batch size, compile, ctx 512, flip off, backcast slicing, MPS, pinned version |
| Important #1–9 (moral hazard, hidden debt, FOIR, DPD, restructuring, AutoPay, para 9, consent, DLG) | §5.2, §2.2/§4, §4, §2.7, §6.7, §2.6/§5.2, §10, §10, §10 |
| Important #10–19 (performing snapshots, OOT split, base rate, planted signature, lead time, percentile score, SHAP families, baselines, XReg, conformal) | §6.4, §2.5/§6.4, §2.4/§6.2, §2.3, §6.4, §6.5, §6.6, §3.1, §3.2, §3.4 |
| Minor (rate wording, EDI at sanctioned, collection days, Soundbox, Malayalam, version pin, lender buttons, config contents, ablation) | §0, §9, §1, §4/§8, §6 TODO |
| Missing (operating costs, lender UI, post-alert adjustment, app screen, weekly dues UI) | §4 margin check, §8 buttons, §6.7, §8 in-app card, §8 section 3 |
| Cuts / pull-forwards | §3 (XReg P2, conformal P40 only), §7 (multi-seed P2), §2.2 (2 store types), §8 (presets, scrubber) |

---

## Changes in v3

| Request | Where |
|---|---|
| Mac GPU available (Apple M4, MPS) | Assumptions; §3.2 MPS device override + fallback env var + memory note; §3.3 coverage decision rule (whole portfolio if fast enough); §11 spike; §13 risks |
| Material UI frontend | §1 layout (`frontend/`, `export.py`, `api.py`; Streamlit removed); §8 rewritten: stack, API contract, screens, MUI component map, fan-chart approach; §11 Track C; §12 checklist |
| Use the project logo | §8.3: trim + transparent copy for the white `AppBar`, favicon from the "G" mark, in-app card and title slide |
| Paytm theme only | §8.2 `theme.ts` tokens: Paytm sky blue #00BAF2 + navy #002E6E, light grey page, white cards, Inter font, risk colours with text labels; logo colours already match |

---

## Changes in v4

Inputs: team research on Paytm business value and on problem validation (Reddit, RBI, IIM-B, MFIN, Kirana Club, competitors).

| Change | Where |
|---|---|
| Re-positioned as a Merchant Credit Intelligence Platform for lenders; revised problem statement; three pillars | Product definition; deck slides 1–4 |
| Baseline is Paytm's existing daily-EDI product, not "rigid loans" in general | Product definition; §4 today's-rule proxy; §7.2; judge Q7 |
| Business value → KPIs + north-star "risk-adjusted contribution per loan" | Product definition; §7.2–7.3; Business impact page |
| Final feature set F1–F9 with priorities | Product definition |
| Demo = one merchant, three futures (seasonal dip / genuine decline / healthy QR switch) + AA consent resolving the switch | Product definition; §2 Ramesh TODO; §6.7; §8 |
| Signal type (seasonal / decline / channel shift) + lender action queue | §6.7–6.8; §8 Action queue |
| Account Aggregator total-income view (synthetic, masked until consent) | §2.2; §4; §6.3; §8 |
| Loan-stacking / over-indebtedness check; a declined applicant beat | §2.4 archetype; §4; §8 Applications |
| Max total repayable in KFS; prolonged-downturn handling | §5.2 |
| Underwriting comparison (approval + disbursement at equal loss rate) | §7.2 |
| Soundbox demoted to `P1` (Hindi only), Telugu `P2` | §9 |
| Merchant interviews + evidence slide + real-data-ready schema | Validation plan; §2.2; §11 "before the hackathon"; Track D |
| "Diversion" renamed "channel shift"; never framed as misconduct | throughout |
| New pages: Applications, Action queue, Business impact; cut order | §8; §11 |

---

## Changes in v5

Inputs: confirmed setup (48 h, 2–4 people, synthetic data only) and 8 simulated merchant-persona interviews ([interviews/SYNTHESIS.md](interviews/SYNTHESIS.md), decisions D1–D11).

| Change | Where |
|---|---|
| Setup confirmed: 48 h, 2–4 people, synthetic data only | Assumptions |
| **No loan messages on the Soundbox** (D1); private channels only: in-app card, SMS mock | F9; §9 rewritten; §1, §8 audio removed |
| **"Same total, guaranteed"** — flex changes timing only; rule re-plans the remaining fixed total (D2) | F4; §0; §5.1–5.3, §5.5; judge Q12 |
| Plain-words shortfall rule on merchant card (D3) | F4; §5.1; §9 |
| **Sweep cap** 50% of daily Paytm settlement, rest via AutoPay (D4) | F4; §0; §2.6; §5 TODO |
| 3-month expected-dues view for the merchant (D5) | F5b; §9 |
| Flex is **opt-in**; fixed default; seasonal monthly plan (D6) | F4; §5.1; §5.4; §12 P1 |
| Target segment: seasonal / volatile / multi-channel merchants (D7) | Product definition |
| AA consent screen design (D8); private, help-first outreach (D9) | F7; F10; §9 |
| Explainable decline to the merchant (D10) | F2; §11 Track D copy |
| New KPIs: bounces and calls avoided; lender NPV gap of same-total (D11) | §7.1; §7.3 |
| Evidence slide labels personas as simulated; new judge Qs 11–12 | §10; §14 |

---

## Build log v6 — real pipeline (TimesFM → backtest → risk → export)

Pipeline: `data_gen.py` → `forecast.py timesfm` (132,396 forecasts, 19.6 min on CPU, resumable chunks) → `backtest.py` → `risk.py` → `export.py` → `data/api/*.json` served by `api.py`. `forecast.py refresh <ids>` re-forecasts only hand-crafted merchants (seconds).

**Forecasts (pre-loan rolling origins, h = 30):** TimesFM beats MA-28 × weekday with zero tuning — WAPE 20.1% vs 21.4%, P10–P90 coverage 80.4% vs 73.5% (target 80%), actual ≥ P40 62.8% (target 60%). Seasonal-naive 27.2%, MA-90 22.5%. Ramesh's TimesFM P40 = ₹2,443/day → limit ₹1,55,000 exactly as in §0.

**Product rule added (v6): flex defers only for a dip that happened last year too.** Paytm QR over the last 28 days ≥ 88% of the same 28 days last year → normal flex; otherwise dues never fall below the re-planned instalment (catch-up on busy days still applies) and the account goes to lender review. Why: without it, flex deferred into dying businesses (decline loss 11.7% → 14.2%). With it, flex ≥ fixed on every portfolio metric: loss 3.48% → 3.41%, defaults 10.9% → 10.75%, squeeze days 32.8 → 31.4, bounces 33.9 → 32.9; seasonal merchants' squeeze days 24.6 → 18.9; lender NPV cost of "same total" ≈ 0. KFS wording: "your dues follow your usual seasonal pattern".

**Underwriting — honest result:** Galla at 20% holdback lends 12% more (₹24.4 Cr vs ₹21.8 Cr) at a higher loss rate (3.41% vs 3.02%). At *equal* loss rate (holdback ≈ 16%) Galla disburses about the same (₹21.2 Cr). In this world decline is unforeseeable at origination, so loss scales with exposure. Galla's underwriting win is *who* gets money (declines the over-leveraged and stackers that today's rule approves), not volume. Don't pitch "more disbursement at equal risk" from this data. `reports/holdback_sweep.csv`.

**Risk model changes:** label horizon 30 → 90 days (DPD ≥ 30 within 30 days of a performing snapshot is nearly impossible); dropped `vintage_days` (loan-age proxy) and `is_food` (no effect); cross-fit evaluation (two merchant halves, each scored out-of-time by a model trained on the other) → 90 held-out defaults instead of 25; baseline = "one missed instalment" (today's practice). Policy layer: *Expected seasonal dip* and *Resolved by AA* → capped to Low; *Channel shift (unverified)* → capped at Medium. Seasonal test = year-over-year (same 28 days last year); AA test = credits vs same period last year (AA returns past statements). Reasons shown only when the data behind them is notable.

**Risk results (held-out, synthetic):** ROC-AUC 0.83 on performing accounts (base rate 1.9%), PR-AUC 0.17. Model alone does *not* beat the missed-instalment rule overall (strategic defaulters give no income signal by construction). Model OR missed instalment: 56% of defaults flagged ≥ 14 days early vs 52%, median lead 29 vs 22 days, at 3.1 vs 1.8 alerts per 100 loans per month. Income-driven defaults (decline archetypes): median lead ~30 days vs ~20 for the rule. Pitch it as "earlier on income-driven defaults, at a stated alert cost", not as a replacement for collections rules.

**Ramesh futures (final):** Base = good year (mild monsoon). A = usual deep monsoon like last year → flex never misses; fixed EDI misses day 189. B = gradual decline from day 40 (April), −45% over 90 days → Galla Medium day 47, High day 97, merchant contacted day 100; today's process first miss day 249, DPD 30 day 306 (one scripted path — quote the portfolio median for evidence). C = Paytm share −45% from day 120 → Medium + AA request day 130 → AA shows total income stable → Low day 136.

## Build log v7 — P1/P2 items

New files: `studies.py` (evidence studies → `reports/studies.json`, shown as tables on Business impact), `live.py` (live encore), `reports/model_card.md`. `loan.simulate` gains `seasonal_monthly` and `monthly_emi` (AutoPay every 30 days, no sweep, merchant saves the daily share). `backtest.run_merchant` gains `policies`, `aa_income`, `salt`.

Fixes: every Action-queue merchant now has its own bundle (158, was 60); an unknown merchant returns 404 and the UI shows "No detail data" instead of silently showing Ramesh.

Dashboard: risk dial (holdback), hazard stress test, forecast-accuracy table, live contribution-per-loan calculator, 8 evidence tables, mock AA consent screen in the phone view, Telugu toggle, "Custom shock (live)" dialog.

**Live encore:** `POST /api/merchants/M0000/simulate {dropPct, paytmShareDropPct, startDay}` re-runs generate → TimesFM → ledgers → risk → bundle in ~1.2 s (TimesFM warms in a worker process at API start, ~6 s). TimesFM runs in its own process because torch and LightGBM's OpenMP runtimes segfault/deadlock together on macOS. UI falls back to the nearest precomputed future on error or after 15 s.

Results (all synthetic):
- Forecast post-processing: festival layer WAPE 20.1% → 17.9% (festival days 31.4% → 21.8%; upper bound, the generator has a built-in uplift); conformal P40 shift → exactly 60% above P40. Evaluated only — **not wired into limits/dues** (would change §0 demo numbers; decide before wiring).
- Limit sensitivity (Ramesh): holdback 15/20/25% × P30/P40/P50 → ₹1,10,000–₹1,65,000; 25% hits the policy cap.
- AA affordability: negligible effect (₹24.4 → ₹24.1 Cr, loss 3.41% → 3.36%) — holdback, not margin, binds for most.
- Repayment arms: % of settlement loss 4.02%; monthly options 9.5–10.5% loss (lowest seasonal squeeze, but merchants must save) → keep monthly as an informed choice, not a default.
- Seeds: flex lower loss in 4/5 behavioural seeds, −0.06 ± 0.09 pp → loss gain not robust; squeeze-day gain (1.1–1.8/loan) is.
- Risk ablation: TimesFM vs baseline forecast features AUC 0.834 vs 0.840 vs none 0.829 → TimesFM does not help the early warning; its value is in limits and dues.
- Calibration: 90-day default 0.9% / 6.8% / 26% for Low / Medium / High.
- Fairness: alert rate tracks default rate except Lucknow (5.0% High alerts vs 1.5% defaults); small per-city samples.
