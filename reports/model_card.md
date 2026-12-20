# Galla Credit — model card (synthetic data only)

All numbers come from a synthetic world of 2,000 merchants plus hand-crafted demo merchants. They show how the system works, not how it would perform on real Paytm data.

## 1. Cash-flow forecast (`forecast.py`)

| | |
|---|---|
| Model | TimesFM 2.5 200M (`google/timesfm-2.5-200m-pytorch`, Apache-2.0), zero-shot; no training or fine-tuning |
| Input | Up to 512 days of daily Paytm QR settlement for one merchant |
| Output | Next 30 days, quantiles P10/P40/P50/P60/P90 |
| Use | P40 sets the limit (conservative income); weekly P40 shapes flex dues; forecast gaps feed the risk model |
| Runtime | ~9 ms per series on CPU (Apple MPS fails inside TimesFM); a 1-lakh-loan nightly batch ≈ 15 min on CPU |

Accuracy on pre-loan rolling origins (782k merchant-days):

| Forecaster | WAPE | P10–P90 coverage (target 80%) | Actual ≥ P40 (target 60%) |
|---|---|---|---|
| TimesFM 2.5 | 20.1% | 80.4% | 62.8% |
| 28-day avg × weekday | 21.4% | 73.5% | 60.3% |
| 90-day average | 22.5% | — | — |
| Same day last year | 27.2% | — | — |

Post-processing, evaluated on held-out merchants (`studies.py forecast`):
- **Festival layer:** WAPE drops 20.1% → 17.9%, and on festival days 31.4% → 21.8%. The synthetic world has a built-in festival uplift, so treat this as an upper bound. It is not yet used for limits or dues.
- **Conformal P40 shift:** the share of days at or above P40 moves from 62.8% to exactly 60.0%.

## 2. Early-warning risk model (`risk.py`)

| | |
|---|---|
| Model | LightGBM, binary, monotone constraints on repayment features |
| Label | DPD ≥ 30 within 90 days of a performing weekly snapshot |
| Features | Forecast gap, income drift (incl. year-over-year), QR behaviour (transactions, payers, bill size), repayment (overdue, bounces), profile (bureau), AA credits when consented. Never used: city, store type, loan age, hidden archetype |
| Validation | Two-fold cross-fit by merchant, out-of-time (cutoff day 600, 30-day purge); 90 held-out defaults |
| Score | Percentile against a frozen reference, mapped so 10% of performing loans are Medium (≥ 40) and 3% High (≥ 70) |
| Policy layer | Unverified channel shift capped at Medium (ask for AA consent); expected seasonal dip or AA-confirmed stable income capped at Low |
| Reasons | LightGBM SHAP contributions summed by feature family; shown only when the data behind them is notable |

Results (held-out):
- **Ranking:** ROC-AUC 0.834, PR-AUC 0.173, against a base rate of 1.9%.
- **Model or missed instalment:** 56% of defaults flagged ≥ 14 days early, median lead 29 days, 3.2 alerts per 100 loans per month.
- **Missed-instalment rule alone:** 52% flagged, 22 days lead, 1.8 alerts per 100 loans per month.
- **Income-driven defaults:** median lead 30 days for the model vs 20 for the rule. Strategic defaults give no income signal; the model cannot see them coming.
- **Calibration by band:** the share defaulting within 90 days is 0.9% (Low), 6.8% (Medium) and 26% (High). The score ranks risk; it is not a probability of default. A lender must calibrate it on real outcomes.
- **Does TimesFM help the risk model?** Not measurably.

  | Forecast features | ROC-AUC |
  |---|---|
  | TimesFM | 0.834 |
  | 28-day avg × weekday | 0.840 |
  | None | 0.829 |

  TimesFM's value is in the limit and the flex dues, not in the early warning.
- **Fairness (city, store type):** alert rates track default rates in most groups. Lucknow is the exception: 5.0% High alerts against a 1.5% default rate, so it is over-alerted and worth watching. Per-city samples are small (150–180 loans, 1–5 defaults).

## 3. Limit and repayment rules (`loan.py`)

These are rules, not learned models. They are disclosed in the KFS:
- **Limit:** the minimum of four caps: a 20% holdback of P40 income, a 12% margin on total income, 2 × monthly Paytm income, and the amount requested.
- **Flex dues:** weekly re-plan around the fixed total. Floor 0.25× EDI, cap 2× EDI. Deferral capped at 30 EDIs.
- **Seasonal deferral rule:** dues fall below plan only if the last 28 days are ≥ 88% of the same 28 days last year.

Backtest (hazard 1×, Galla limit):

| | Fixed daily | Flex |
|---|---|---|
| Loss | 3.48% | 3.41% |
| Squeeze days | 32.8 | 31.4 |
| Seasonal merchants' squeeze days | 24.6 | 18.9 |

- **Robustness:** flex has the lower loss in 4 of 5 behavioural seeds, a mean difference of −0.06 ± 0.09 pp. The loss gain is small and not robust; the squeeze-day gain (1.1–1.8 days per loan) holds in every seed.
- **Monthly options:** they roughly triple the loss (9.5–10.5%), because without a daily sweep the merchant has to save the money. Keep them as a choice only for merchants with lumpy income.

## 4. Known limitations

- Synthetic world: behaviour, festival uplift, AA data and fees are all assumptions.
- Only behavioural randomness is re-seeded. Re-sampling whole worlds needs a TimesFM re-run per world (~20 min each).
- Merchant copy in Telugu is machine-drafted and needs a native speaker's review.
- The live encore re-runs the full chain for Ramesh only (~1 s per run once warm).
