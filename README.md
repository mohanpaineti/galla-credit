<p align="center">
  <img src="logo.png" alt="Galla Credit" width="220">
</p>

<h3 align="center">AI-adaptive daily loan repayments for small merchants</h3>

<p align="center">
  Built for the Paytm AI Hackathon · TimesFM 2.5 · LightGBM · FastAPI · React + Material UI
  <br>
  <b><a href="https://galla-credit.vercel.app">Live demo</a></b> (static build, synthetic data)
</p>

---

## The problem

A kirana shop that borrows ₹2,00,000 through its QR-payments provider repays a **fixed amount every day** (about ₹617), taken from its QR settlement. But a shop's income isn't fixed. It dips in the monsoon, jumps at festivals and drops on slow weekdays. On a bad day the fixed instalment eats the cash the shop needs for stock, the auto-debit bounces, and a seasonal dip turns into a default.

## What Galla Credit does

Galla Credit keeps the **total repayable fixed** and lets the **daily amount follow the shop's expected income**: less on slow days, more on busy days.

| Step | What happens | How |
|---|---|---|
| **1. Size the loan** | Limit from conservative Paytm income, profit margin and existing loans; plain-language reasons for every decline | TimesFM 2.5 forecasts 30 days of daily QR income (P10–P90); the limit uses the cautious P40 |
| **2. Flex the repayment** | Each week dues are re-planned around the shop's forecast, inside a disclosed floor and cap; never more than 50% of a day's settlement | Rule engine in `loan.py`. Dues defer only for a dip that also happened last year |
| **3. Warn early** | Daily 0–100 risk score with Low / Medium / High bands, the top reasons, and a signal type: seasonal dip, genuine decline, or customers switching to another QR | LightGBM with monotone constraints and SHAP-based reasons |
| **4. Talk privately** | The merchant sees tomorrow's due, the next 13 weeks and why dues changed, in the app or by SMS (English/Hinglish or Telugu). A suspected QR switch triggers a bank-data (Account Aggregator) consent request, not a penalty | `export.py` merchant view |

## Screenshots

**New applications.** Galla's limit beside today's rule, with the binding constraint and the message the merchant would get. Galla declines the over-leveraged applicant that today's rule approves.

![Applications](docs/screenshots/01-applications.jpg)

**Action queue.** Active loans ranked by early-warning score, with signal type, top reason and owner.

![Action queue](docs/screenshots/02-action-queue.jpg)

**Merchant view.** Ramesh's loan under one of five possible futures. Scrub or play through the year and flip between today's fixed instalment and Galla flex.

![Merchant overview](docs/screenshots/03-merchant-overview.jpg)

**Risk monitoring.** Forecast vs actual income, the merchant's cash after repayment, the risk score and a timeline that compares Galla's alerts with today's "first missed payment".

![Risk timeline](docs/screenshots/04-risk-timeline.jpg)

**What the merchant sees.** A private app card and SMS (Telugu shown), plus a mock bank-data consent screen when customers seem to have moved to another QR.

![Merchant phone view](docs/screenshots/05-merchant-phone.jpg)

**Business impact.** The lender's risk dial (how much to lend at what loss rate), the stress test and the evidence tables.

![Business impact](docs/screenshots/06-business-impact.jpg)

## Results (synthetic portfolio of 2,000 merchants)

| | Today | Galla |
|---|---|---|
| Forecast error (WAPE), TimesFM vs 28-day avg × weekday | 21.4% | **20.1%** |
| Forecast P10–P90 coverage (target 80%) | 73.5% | **80.4%** |
| Loss rate, fixed EDI vs flex (same Galla limit) | 3.48% | **3.41%** |
| Squeeze days per loan for seasonal merchants (cash short of running costs) | 24.6 | **18.9** |
| Defaults flagged ≥ 14 days early (missed-instalment rule vs model or rule) | 52% | **56%** |
| Median warning lead time (same comparison) | 22 days | **29 days** |

**What the data does *not* show:**
- **No extra lending at equal risk.** At the default 20% holdback Galla lends 12% more at a higher loss rate (3.41% vs 3.02%). At the same loss rate it lends about the same. The win is *who* gets credit, not how much.
- **Flex's lower loss is small and not robust:** it wins in 4 of 5 random seeds. The reduction in squeeze days holds in every seed.
- **Strategic defaulters give no income signal**, so the model can't warn about them. It helps most on genuine income declines (about 30 days of warning vs 20).
- **TimesFM helps the limit and the dues, not the risk model:** the same model built on simpler forecasts scores the same.

Full details: [reports/model_card.md](reports/model_card.md) and the build log in [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md).

## How it works

```mermaid
flowchart LR
    A[data_gen.py<br>synthetic merchants<br>hidden truth vs observables] --> B[forecast.py<br>TimesFM 2.5 rolling forecasts<br>132k series]
    B --> C[backtest.py<br>limits + daily ledgers<br>today vs fixed vs flex]
    C --> D[risk.py<br>LightGBM early warning<br>score, band, reasons]
    D --> E[studies.py<br>evidence tables]
    C & D & E --> F[export.py<br>JSON bundles]
    F --> G[api.py<br>FastAPI]
    G --> H[frontend<br>React + MUI console]
    I[live.py<br>custom shock in ~1 s] --> G
```

Everything is **precomputed, then served**: the dashboard reads JSON and never waits on a model. The one exception is the **live custom shock**, which re-runs the whole chain for the demo merchant in about a second.

## Run it locally

Requirements: Python 3.12, Node 20+, about 2 GB free disk. The first run downloads the TimesFM weights (~800 MB) from Hugging Face.

```bash
git clone https://github.com/mohanpaineti/galla-credit.git
cd galla-credit
```

```bash
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

```bash
(cd frontend && npm install)
```

Build all the data, forecasts, models and dashboard JSON. The first time, use `--full` (about 35 minutes on a laptop CPU, mostly TimesFM). After that, `./run_all.sh` takes about 6 minutes.

```bash
./run_all.sh --full
```

Start the app and open http://localhost:8000:

```bash
.venv/bin/uvicorn api:app --port 8000
```

For frontend development with hot reload (it proxies `/api` to port 8000, and falls back to bundled demo data if the backend is down):

```bash
cd frontend && npm run dev
```

### Static demo build (what's on Vercel)

No Python backend: the site serves a committed snapshot of the exported JSON (`frontend/public/data`, refreshed by `run_all.sh`). Everything works except the live custom shock, which falls back to the nearest precomputed future.

Vercel deploys it from GitHub on every push to `main` (settings in `vercel.json`). To build it locally:

```bash
cd frontend && npm run build:static
```

### Self-checks

```bash
.venv/bin/python loan.py
```

```bash
.venv/bin/python live.py
```

## Project layout

```
config.py        every fixed number (rates, holdback, floor/cap, bands, alert rates)
data_gen.py      synthetic world: 2,000 merchants + Ramesh (5 futures) + Anil (over-leveraged)
forecast.py      TimesFM 2.5 + baselines, rolling origins, accuracy metrics
loan.py          limit engine, contract/KFS, flex rule, daily ledger simulator
backtest.py      portfolio backtest (today vs Galla fixed vs Galla flex), holdback sweep
risk.py          early-warning model, score bands, signal types, reasons
studies.py       evidence studies (sensitivity, repayment options, seeds, ablation, fairness)
export.py        JSON bundles for the dashboard
api.py           FastAPI: bundles, decisions, AA consent, live simulate, built frontend
live.py          live custom-shock run (TimesFM in a worker process)
run_all.sh       rebuild everything in order
frontend/        React + TypeScript + Material UI lender console
reports/         model card, metrics, evidence tables
interviews/      8 simulated merchant-persona interviews (AI role-play) and synthesis
```

## Data and disclaimers

- **All data is synthetic.** No real merchant, Paytm or bureau data is used. Names are generated.
- The merchant interviews are **simulated personas (AI role-play)**, not real interviews.
- Fees and costs in the business-impact calculator are **placeholders**, not Paytm figures.
- Telugu copy is machine-drafted and needs a native speaker's review.
- A hackathon prototype, not affiliated with or endorsed by Paytm.
- TimesFM 2.5 is © Google, Apache-2.0.
