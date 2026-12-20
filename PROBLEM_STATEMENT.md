# Galla Credit – Problem Statement & Solution Explained

> Source: idea brief for the Paytm AI Hackathon, saved verbatim (inline stock-image links removed).

Let's break this down from a **business, banking, AI/ML and technical implementation perspective** so you can clearly understand what problem we are solving, why it matters to Paytm, how the AI models work, and how the complete system operates.

The central idea behind Galla Credit is:

**Instead of forcing merchants to repay loans through fixed daily instalments, we make their repayments adapt to their actual business income using AI.**

Think of it as an intelligent loan repayment system that understands how much money a shop is likely to earn every day.

# 1. First, understand the actual problem

Imagine a small kirana shop in Hyderabad.

The shop owner takes a ₹2,00,000 business loan from a bank through Paytm.

The lender says:

- Loan amount: ₹2,00,000
- Tenure: 12 months
- Interest rate: Fixed
- Repayment: ₹500 per day

The merchant agrees to repay ₹500 every day from their Paytm QR settlement.

**But here's the problem.**

A kirana shop doesn't earn the same amount every day.

| Day       | Shop income | Fixed repayment |
| --------- | ----------- | --------------- |
| Monday    | ₹4,000      | ₹500            |
| Tuesday   | ₹3,500      | ₹500            |
| Wednesday | ₹800        | ₹500            |
| Thursday  | ₹400        | ₹500            |
| Friday    | ₹600        | ₹500            |
| Saturday  | ₹5,000      | ₹500            |
| Sunday    | ₹7,000      | ₹500            |

On good days, ₹500 is manageable.

But what happens on Wednesday, Thursday and Friday?

- The merchant has very little cash flow.
- The repayment may fail or create a shortfall.
- The shortfall may get added to subsequent instalments.
- The merchant accumulates repayment pressure.
- Eventually, the merchant may become overdue.

This is the fundamental problem.

**The loan repayment schedule doesn't understand the merchant's business cash flow.**

## There is another problem: Paytm cannot see everything.

Imagine the merchant starts accepting payments through PhonePe instead of Paytm.

The shop might still be generating ₹5,000 daily.

But Paytm sees only ₹1,000 because customers are paying through another QR provider.

Paytm might interpret this as declining business income.

This creates another challenge:

- Is the merchant's business actually declining?
- Is the merchant experiencing financial stress?
- Or is the merchant diverting transactions to another UPI provider?

This is called the **QR diversion problem**.

# 2. What exactly are we proposing?

Our solution is Galla Credit.

We introduce intelligence into three major lending activities:

1. Loan limit calculation.
2. Daily repayment calculation.
3. Early identification of potential defaults.

Instead of using a fixed repayment schedule, we use AI to understand the merchant's future cash flow and adjust repayments within pre-agreed boundaries.

# 3. How our AI solution works

There are two primary AI models and one decision engine.

## Galla Credit architecture

- **Merchant transaction data** — Daily QR inflows · Historical sales · Calendar · Weather · Bureau data
- **AI Model 1: TimesFM 2.5** — Cash-flow forecasting. Predicts the next 30 days of merchant income, including uncertainty.
- **Limit engine** — Uses conservative income forecast to calculate affordable loan exposure.
- **Repayment engine** — Calculates flexible daily instalments within the disclosed floor and cap.
- **AI Model 2: LightGBM** — Default risk prediction. Predicts the probability of repayment trouble and generates explainable reasons.
- **Lender decision + early warning** — Approve · Adjust within contract · Alert · Human review
- **Merchant communication** — AI Soundbox delivers repayment reminders in the merchant's language.

## Component 1: Forecast merchant income using TimesFM 2.5 (AI Model 1)

Our input is the merchant's historical daily QR income.

| Date  | QR income |
| ----- | --------- |
| Dec 1 | ₹3,000    |
| Dec 2 | ₹3,500    |
| Dec 3 | ₹2,800    |
| Dec 4 | ₹4,000    |
| Dec 5 | ₹1,200    |
| Dec 6 | ₹5,500    |
| Dec 7 | ₹6,000    |

We provide historical income to TimesFM 2.5 and ask it to forecast the next 30 days. We want quantile forecasts, not a single number.

| Forecast | Meaning           | Predicted income |
| -------- | ----------------- | ---------------- |
| P10      | Very pessimistic  | ₹1,000           |
| P40      | Conservative      | ₹2,000           |
| P50      | Median prediction | ₹2,500           |
| P90      | Optimistic        | ₹4,500           |

(Illustrative numbers.)

**Why quantiles?** A ₹2,500 forecast is uncertain. Using the average could give a loan the merchant can't afford in a bad week, so we use a conservative forecast such as P40 to avoid overestimating repayment capacity.

### Features

- Historical daily QR income.
- Day of the week.
- Festivals such as Diwali and Onam.
- Month-end patterns.
- Monsoon and weather information.
- Historical zero-sale days.
- Merchant-specific seasonality.

Technical consideration: TimesFM's covariate support and quantile output need to be implemented using its actual supported forecasting interface. Calendar and weather features may need to be incorporated through supported covariate inputs or a separate adjustment layer.

**Output:** Next 30 days of predicted merchant income, including uncertainty.

## Component 2: Intelligent loan limit calculation

Example: conservative daily income ₹2,000; maximum allocated repayment capacity (illustrative 20%) = ₹400/day indicative repayment capacity.

The limit engine uses this repayment capacity, along with tenure, APR, existing obligations and lender policies, to calculate an affordable loan amount (e.g. Merchant A ₹2L, Merchant B ₹1L, Merchant C ₹40,000).

**Output:** An indicative loan limit for the lender to approve.

Important: P40 income alone is not sufficient to calculate a safe loan. We must account for business operating costs, other debts, existing repayments and the actual loan amortisation schedule.

## Component 3: Flexible daily instalments (key innovation)

Merchant has agreed to: Loan ₹2,00,000; fixed APR; fixed tenure; minimum daily repayment ₹100; maximum daily repayment ₹700 (illustrative floor/cap). The repayment engine generates a daily schedule from the income forecast.

| Day       | Fixed repayment | Galla Credit |
| --------- | --------------- | ------------ |
| Monday    | ₹500            | ₹300         |
| Tuesday   | ₹500            | ₹400         |
| Wednesday | ₹500            | ₹150         |
| Thursday  | ₹500            | ₹100         |
| Friday    | ₹500            | ₹200         |
| Saturday  | ₹500            | ₹600         |
| Sunday    | ₹500            | ₹700         |

Slow days → repayment decreases. Good days → repayment increases.

**Important financial distinction:** The schedule must keep fixed principal, interest and maturity obligations consistent. Floor, cap, treatment of shortfalls and any final adjustment must all be disclosed in advance. The lender must approve and contractually authorise the schedule.

# 4. Component 4: Predicting loan default using LightGBM (AI Model 2)

TimesFM: "What is likely to happen to the merchant's income?" LightGBM: "How likely is the merchant to face repayment trouble?"

| Feature           | What it tells us                                          |
| ----------------- | --------------------------------------------------------- |
| Forecast income   | Expected future cash flow                                 |
| Forecast error    | Difference between predicted and actual income            |
| Income drift      | Whether income is continuously declining                  |
| QR share          | Whether Paytm's share of merchant transactions is falling |
| Repayment history | Previous missed payments                                  |
| Bureau score      | Existing credit behaviour                                 |
| Bounce history    | Failed repayment attempts                                 |

Merchant A: historically ₹5,000/day, now ₹4,800, good repayment, stable QR share.
Merchant B: historically ₹5,000/day, Paytm QR now ₹1,000/day, other income unknown, previously good repayment, Paytm QR share falling sharply → possible diversion → model raises risk.

Caution: falling Paytm QR share is not proof of diversion or distress (new QR provider, cash, seasonality). Consented Account Aggregator data and other permitted signals can help distinguish.

**Output (illustrative):** Risk score 78/100 (a score, not a PD). Reasons: Paytm QR income down 45%; forecast error up over last 2 weeks; recent repayment delays. Recommended action: alert lender and review repayment schedule. SHAP explains feature contributions — lenders should not get a black-box score.

# 5. Component 5: Early warning system + AI Soundbox

1. Day 1 – Normal: income and repayments stable. Low risk.
2. Day 7 – Income decline: actual income consistently below forecast. Medium risk.
3. Day 12 – Risk detected: income drift and repayment stress increase. High risk.
4. Day 14 – Lender notified: evaluates an eligible contractual intervention.
5. Day 15 – Merchant informed: AI Soundbox reminder in preferred language.

Hindi: "आपकी दुकान की कमाई में कुछ कमी आई है। आपकी अगली किस्त की जानकारी के लिए Paytm ऐप देखें।"
Telugu: "మీ దుకాణం ఆదాయం కొంత తగ్గింది. మీ తదుపరి వాయిదా వివరాల కోసం Paytm యాప్‌ను చూడండి."

A public-facing Soundbox should not disclose sensitive loan or financial information to customers or other people nearby.

# 6. End-to-end merchant journey

1. Merchant applies for ₹2 lakh through Paytm.
2. Historical QR inflows, repayment records and consented financial data are processed.
3. TimesFM forecasts daily income for next 30 days.
4. Limit engine recommends a loan limit from conservative cash-flow estimates.
5. Regulated bank/NBFC approves or rejects loan and contractual terms.
6. Flexible schedule begins: daily instalments vary within agreed floor and cap.
7. LightGBM continuously monitors repayment risk.
8. Early warning: lender gets advance warning and can take an authorised action.
9. Merchant receives Soundbox communication in preferred language.

# 7. Why is this valuable to Paytm?

If Galla Credit reduces defaults, partner lenders may expand their lending book to Paytm's ~10 lakh loan-eligible merchants.

| Stakeholder        | Benefit                                                  |
| ------------------ | -------------------------------------------------------- |
| Merchant           | Repayments better aligned with business income           |
| Bank/NBFC          | Better risk visibility and potentially fewer defaults    |
| Paytm              | Better loan portfolio performance and partner confidence |
| Paytm Intelligence | Potential to commercialise risk intelligence             |

Paytm does not need to become the lender; the regulated bank/NBFC owns the credit decision.

# 8. How will we build the prototype?

Synthetic dataset simulating 2,000 Indian kirana shops.

## Step 1: Generate synthetic merchant data

2,000 merchants × 365 days. Columns: merchant_id, date, qr_inflow, weekday, festival_flag, weather, paytm_share, repayment_amount, default_label.

Simulate: Diwali and Onam peaks; monsoon declines; month-end patterns; zero-sale days; sudden income drops; QR diversion; repayment failures.

## Step 2: Train TimesFM 2.5

Train or run TimesFM inference for next 30 days. Evaluate: MAE, RMSE, quantile loss, prediction interval coverage. Compare against 90-day moving-average baseline.

## Step 3: Build the repayment engine

Affordable loan limit; daily instalment floor; daily instalment cap; flexible repayment schedule. Respect contractual loan amount, interest and maturity.

## Step 4: Train LightGBM

Predict a defined repayment-risk outcome. Evaluate: ROC-AUC, KS, precision and recall, false-positive rate, early-warning lead time. SHAP explanations.

## Step 5: Build the lender dashboard

1. Merchant overview: profile, loan details, repayment status.
2. Cash-flow forecasting: historical QR income + next 30-day forecast.
3. Repayment comparison: fixed vs flexible.
4. Risk monitoring: risk score, reason codes, early-warning timeline.

## Step 6: Soundbox voice demo

Generate Hindi and Malayalam voice messages using an Indian-language TTS engine. Play when a merchant's risk status changes.

# 9. Demo day

**Demo merchant: Ramesh Kirana Store** (synthetic) — Loan ₹2,00,000; current risk score 68/100; forecast income ₹2,400/day; today's repayment ₹250.

Demo sequence:

1. Show historical income.
2. Run TimesFM, display 30-day forecast.
3. Show calculated loan limit.
4. Compare fixed vs flexible schedules.
5. Inject sudden income decline + QR diversion event.
6. Show LightGBM raising risk score.
7. Show lender warning, play Soundbox message.

Most powerful moment — same merchant under two systems:

- Traditional: fixed repayment demands continue despite declining income.
- Galla Credit: detects change, adjusts eligible schedule within contract, warns lender before a potential missed payment.

# 10. Things to validate

| Area               | What we need to validate                                                                                |
| ------------------ | ------------------------------------------------------------------------------------------------------- |
| TimesFM            | Actual quantile and covariate support                                                                   |
| QR diversion       | Paytm alone cannot observe transactions on competing UPI apps                                           |
| Repayments         | UPI AutoPay mandates and lender-approved variable debit arrangements must support the proposed schedule |
| Loan tenure        | Flexible instalments must not silently change the agreed maturity or total contractual dues             |
| RBI compliance     | Lender remains responsible for underwriting and credit decisions                                        |
| AI explainability  | Risk scores need reason codes and human review                                                          |
| Default evaluation | Synthetic default labels are useful for demos but cannot establish real-world predictive performance    |

RBI Digital Lending Directions, 2025 and applicable payment mandate rules must be checked against the exact repayment mechanism before claiming compliance. Contractual payment holidays and step-downs need lender and legal approval.

# 11. What makes this innovative

1. **Predictive lending** — predict what the merchant can earn, not only historical credit scores.
2. **Cash-flow-based repayment** — align daily repayment with earning patterns while respecting agreed terms.
3. **Proactive default prevention** — detect stress early instead of waiting for a missed repayment.

## One-minute pitch

"Galla Credit is an AI-powered cash-flow-based merchant lending solution for Paytm. Today, small merchants repay loans through relatively rigid daily instalments, even though their business income fluctuates because of festivals, weather and seasonal demand. This creates repayment pressure and increases default risk. We solve this using two AI models. First, TimesFM 2.5 forecasts each merchant's next 30 days of QR income and helps calculate a conservative loan limit and a flexible repayment schedule. Second, LightGBM monitors changes in income, forecast accuracy, repayment history and transaction patterns to identify potential defaults before they happen. When risk increases, the system alerts the lender, who can take an appropriate pre-approved action. The merchant receives communication through Paytm's AI Soundbox in their preferred language. Our objective is simple: make merchant loan repayments match the realities of small businesses, reduce defaults, improve lender confidence and ultimately help Paytm expand its merchant lending business."

**Final take:** The strongest part is connecting forecasting, lending decisions, repayment optimisation and early-warning intelligence into one continuous system — an AI-first lending solution, not just another loan dashboard.
