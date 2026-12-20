# Galla Credit — Plan Review

Reviewed: `IMPLEMENTATION_PLAN.md` against `PROBLEM_STATEMENT.md`. Panel: ML engineer (TSFM + credit risk), NBFC credit-ops (daily-EDI, RBI, UPI/settlement), hackathon judge.
Date: 2026-12-20. Web checks done against the TimesFM source on GitHub `master`, the HF model card, PyPI, and rbi.org.in.

---

## Verdict

The plan is strong. It fixes most of the brief's number errors, uses hidden-truth synthetic data, a grouped out-of-time split and honest caveats. The TimesFM API it assumes is essentially correct. But the core evidence slide ("flex reduces defaults vs fixed") is circular as designed, and under the settlement-sweep collection model it could even come out backwards. The Ramesh limit number contradicts the plan's own limit formula. The build order has a dependency the 48 h timeline doesn't allow for. Fix those three before writing code. The rest is tuning.

---

## Critical issues (must fix before building)

### C1. §7 / §2.6 / §5.4: "Flex reduces defaults" is true by definition
- **Problem:** Default = arrears ≥ 30×due. Arrears are measured against each policy's own schedule. Flex lowers the due on bad days and lets the balance lag the reference path by up to K = 15 EDIs without counting any of it as arrears. So flex shows fewer "defaults" mechanically, even when the lender has collected less money. Any judge from lending will spot this.
- **Fix:** Use **policy-neutral outcomes** for the fixed-vs-flex comparison:
  1. Unpaid balance at maturity plus 30/90 days (loss proxy).
  2. Lag behind the reference amortisation path ≥ 30×E (economic delinquency).
  3. NPV of collections at the contract rate.
  4. Merchant "stress days" (due > 30% of the day's inflow).
  Keep "arrears vs own schedule" only for the operational DPD view, and label it as such.

### C2. §2.6 vs §5.2: The two ledgers disagree, and there is no behavioural default channel
- **Problem:**
  - §2.6 says the merchant pays `min(due, settlement − opex − other_debt)`.
  - §5.2 says collection = `min(s_t, settlement_t)`, i.e. a sweep.
  - Under a real settlement sweep the lender is paid **first**, so opex is irrelevant. Fixed EDI then "defaults" only when QR settlement itself drops below the EDI, i.e. on near-zero days or under diversion.
  - Flex collects *less* on bad days, so with no behavioural response, flex can show **equal or worse** lender outcomes. The merchant harm under fixed EDI is a working-capital squeeze, and in reality that squeeze causes default through the merchant **moving QR traffic to another provider to dodge the sweep**, or closing the shop. The plan does not model this.
- **Fix:**
  - Pick one collection model: sweep plus a UPI AutoPay fallback, which matches Paytm's real product (see the facts table).
  - Add a hidden behavioural rule. For example: if the post-sweep cash left for the merchant is below their hidden opex for ≥ X of the last 14 days, the hazard of diversion or closure rises.
  - State this assumption on the evidence slide and show sensitivity to it (e.g. hazard ×0.5/×1/×2).
  - Without this rule there is no causal reason flex should reduce defaults.

### C3. §0 / §4: Ramesh's "₹1.55L" contradicts the plan's own limit formula
- **Problem:**
  - FOIR-only maths checks out: 0.2 × 2,400 / 0.0030825 = ₹1,55,716.
  - But §4 also applies `tenure_haircut` (min monthly index, floored at 0.7) → ≈ ₹1.09L.
  - It also applies `policy_cap = 1.5 × monthly avg QR`. At ~₹2.4–2.8k/day that is ₹1.08–1.26L.
  - Either constraint binds well below ₹1.55L. The plan stacks P40, then the min-month haircut, then FOIR, then the policy cap: triple conservatism. Most merchants will get tiny limits.
- **Fix:**
  - Choose one source of conservatism for the level. Either use P40, or use a P50 level with the seasonal haircut — not both.
  - For a *flex* product, size on the **mean** seasonal index over the tenure, not the worst month. The corridor absorbs the slow months. This is a pitch point in itself: *"flex lets the lender safely lend more than fixed EDI, because fixed must be sized for the worst month."*
  - Generate every demo number from `config.py` and print the binding constraint.

### C4. §5.2: The corridor does not guarantee maturity, and the catch-up is underspecified
- **Problem:**
  - `days_left_in_window` is undefined.
  - `E×w_t` keeps the **original** EDI even after the balance lags, so it no longer amortises the actual balance. Interest on the lag is never recovered, except through the vague catch-up.
  - Clipping at F/C is asymmetric, so mean(s) ≠ E even when mean(w) = 1.
  - `max(0, ·)` ignores being ahead of schedule.
  - Nothing says what happens to a residual at day N.
  - The "final true-up in the last 30 days" is effectively a **balloon payment** (up to 2E/day) that lands exactly when a stressed merchant can least pay. Expect a default spike in the final month.
- **Fix:**
  - Re-amortise at every weekly re-plan: `E_t = EDI(B_t, r, N − t)`, then `s_t = clip(E_t × w_t, F, C)`, with w renormalised so that Σs over the week ≈ 7·E_t after clipping (one fixed-point pass).
  - This amortises to zero by N by construction whenever the cap isn't binding. It also removes the separate catch-up term.
  - Keep K only as a trigger for lender review, not as a formula.
  - State in the contract and the KFS: **anything unpaid at N is overdue, with normal DPD/SMA treatment. Maturity is never extended.**
  - Compute the KFS min/max interest **analytically from the rule** (best case: always at cap; worst case: lag pinned at K, then cap), not from "simulated paths" that depend on the model.

### C5. §11 timeline: Dependency inversion
- **Problem:**
  - Risk labels (Track A, hours 8–14) need the flex ledger.
  - The flex ledger needs weekly rolling forecasts.
  - Those forecasts are scheduled for Track B, hours 14–22, while LightGBM is trained in the same 14–22 slot.
  - Rolling forecast features (pinball loss, actual/P40) also need all of them.
  - §3 says "~26 origins", but weekly over 365 days is **52 origins** (~104k series), plus ~13 pre-loan origins.
- **Fix:**
  - Start the TimesFM batch job as soon as the generator is frozen (~hour 6) and run it in the background.
  - Give the ledger and risk features a **pluggable forecaster**. Build everything first with the weekday-profile MA-28 baseline, then swap in TimesFM.
  - If the TimesFM batch is late, run the risk model on 500 merchants.

### C6. §3.1: TimesFM performance/config traps (verified in source)
- `per_core_batch_size` defaults to **1**. The plan's config doesn't set it, so "batch all 2,000" will actually run one series at a time. Set it to 64–256.
- Device is **CUDA or CPU only**: no Apple MPS. On a Mac it runs on CPU.
- `from_pretrained(..., torch_compile=True)` is the default. On a laptop CPU, torch.compile can be slow to warm up or fail. Use `torch_compile=False` unless measured otherwise, and warm the model up at Streamlit start.
- Every series is padded to `max_context`, so cost is set by `max_context`, not by series length. Use `max_context=512` (pre-loan history is 365 days).
- `force_flip_invariance=True` **doubles** compute. For non-negative sales it is safe to turn off.
- If you compile with `return_backcast=True` (required for `forecast_with_covariates`), the plain `forecast()` output becomes **backcast + forecast**, and `quant[..., 4]` slicing silently returns backcast values. Use a separate compiled model for XReg, or slice `[:, -horizon:]`.
- **Estimate (not measured):** ~0.4 GFLOP/token × 32 tokens × 2 (flip) ≈ 26 GFLOP per series at ctx 1024. 130k series ≈ 3.4 PFLOP, i.e. **~1–3 h on a laptop CPU**. At ctx 512 with flip off, expect ~4× less. Feasible, but only as a background job. Measure it in the hour-1 spike.

---

## Important issues (should fix)

### Business, regulation and the money flow

1. **Moral hazard / diversion vs flex (§5.2, demo):**
   - The merchant will reasonably ask: "if my Paytm QR income drops, does my EDI drop?" With the C4 fix the level stays E_t and only the *shape* follows the forecast, so diversion does not reduce dues. State this explicitly.
   - It also means flex does **not** soften a sustained decline. For Ramesh's shock, the benefit is the **early warning**, not a lower EDI. Script the demo that way (see §Demo below), or the money shot will look like flex did nothing.

2. **§4 `other_debt_daily` is hidden truth (§2.1) but the limit engine uses it.** That is leakage. Use a noisy bureau-reported obligation as the observable.

3. **§4 FOIR on gross QR:**
   - For a sweep product, sizing on a QR-settlement holdback % is actually correct for *collectability*.
   - It is not affordability, though. Rename it "settlement holdback %".
   - Add a second check: `margin × est_total_income − bureau_obligations ≥ EDI`, with margin 8–15%. The brief explicitly asks for operating costs; the plan has only a FOIR proxy for them.

4. **§2.6 Label "arrears ≥ 30×EDI ≈ 30 DPD" is not DPD.**
   - With partial payments, arrears in EDI units understate DPD.
   - Compute true DPD by FIFO allocation of payments to the oldest dues.
   - Label = first day DPD ≥ 30, which is SMA-1 entry; NPA is > 90.
   - Real daily-EDI lenders often define the event of default as **7 missed EDIs** (Muthoot's digital EDI schedule of charges). Consider DPD ≥ 7 as a secondary, earlier label.

5. **Restructuring risk (§6.6, §10):**
   - A formula-based flex schedule, pre-agreed at sanction and applied to every borrower in the product, is a product feature.
   - But a "lender takes a pre-approved action **because the risk score is high**" (step-down, corridor relief) is a concession given for financial difficulty. Under RBI's prudential framework that is likely to count as **restructuring**, with asset-classification consequences.
   - Keep post-alert actions to: human review, AA consent request, outreach, and monitoring.
   - Not verified against the current IRACP text — confirm with lender legal.

6. **UPI AutoPay mechanics (§10, §8):**
   - The RBI E-mandate Framework 2026 requires a pre-debit notification ≥ 24 h before **each** debit.
   - Variable-amount mandates are allowed up to a customer-set maximum.
   - Debits ≤ ₹15,000 need no additional factor of authentication (AFA).
   - So any AutoPay-collected due must be fixed by T-1, and **a shock-triggered re-plan can only change dues from T+2**. Show this in the demo; it is a credibility win.
   - This is also the best answer to "why not just take X% of daily settlement?" (see Q2).

7. **§10 "repayments flow to the lender's account":** Confirmed (DL Directions 2025, para 9(ii)–(iii)).
   - A settlement sweep run by Paytm, which is both the LSP and the PA, is exactly the grey zone para 9 targets: no LSP pool accounts, and no LSP control of the fund flow.
   - Industry FAQ readings say PAs may collect only if the lender is the PA's merchant and settlement goes straight into the lender's account.
   - Present it as "collection is structured as a split settlement to the RE's account. To validate with lender legal." **Do not** call it the current compliant practice.

8. **"Data only with explicit consent", "cooling-off", "grievance officer" (§10):**
   - Cooling-off (para 10) and grievance officer (para 11) are confirmed.
   - The consent wording was not checked clause by clause.

9. **Plan omits DLG/FLDG.** For a lending-business judge, "better risk visibility → lower DLG exposure (capped at 5% of the portfolio, para 23)" is a strong Paytm-economics line. Add it to the business slide.

### ML and modelling

10. **§6.2 snapshot evaluation is inflated by current arrears.**
    - A merchant already at 20×EDI arrears who reaches 30× within 30 days is trivially predictable, and those rows will dominate AUC.
    - Report the headline metrics on **"currently performing" snapshots** (DPD = 0 or arrears < 1–2 EDI). That is the real early-warning claim. Keep all-snapshot metrics as secondary.

11. **§6.4 out-of-time split:**
    - All loans originate on the same day (day 365), so "first 8 vs last 4 months" is really a **loan-age** split. The last 4 months contain the true-up/balloon dynamics and right-censored labels (t+30 > N).
    - Fixes:
      - Stagger origination over ~6 months (e.g. day 300–480, so history is 300+ days).
      - Purge a 30-day gap between train and test.
      - Drop or censor snapshots where t + 30 > N.

12. **§6.2 positive rate:**
    - With the archetype mix in §2.4 (~30% of merchants in distress, diversion or strategic default), the merchant-level default rate could easily reach 15–25%. That is unrealistically high for a partner book.
    - The snapshot-level rate will be ~1–2%, not 3–8%, because only ~4 weekly snapshots per defaulter are positive.
    - Calibrate the generator to a target merchant-level default rate of ~5–10% and report the snapshot base rate next to PR-AUC.

13. **§2.2 diversion signature is planted.**
    - The generator *defines* "diversion lowers payers but keeps ticket size", so the model "discovering" it is circular.
    - Real distress also lowers footfall with a stable ticket.
    - Add overlap: make distress lower payers too, with noise. Then present the diversion reason code as "a pattern consistent with", which the plan already words well.

14. **§6.4 lead time:**
    - "First score ≥ threshold → default" rewards noisy early alarms. A merchant flagged in month 1 for noise gets credited with a 300-day lead.
    - Fixes:
      - Use the first crossing within the 60–90 days before default, staying above threshold (or with ≥ 2 consecutive alerts).
      - Always pair lead time with an **alert-volume / false-alarm rate** (alerts per 100 merchants per month).
      - Report the rule baseline at the **same alert volume**.

15. **§6.4 score = percentile rank within the portfolio:**
    - "High ≥ 70" then flags a fixed 30% of the book whatever the true risk.
    - A portfolio-wide shock cannot raise scores.
    - Ramesh's shocked score is ranked against what?
    - Fix: rank against a **frozen reference distribution** (OOT test scores), or set bands on raw log-odds thresholds chosen at a target alert rate.

16. **§6.5 SHAP reason codes:** The correlated drift features (7d/90d, 7d/28d, 28d slope, CUSUM) will split credit between them and make reason codes flicker week to week. Aggregate SHAP **by feature family** (Forecast gap, Income drift, QR behaviour, Repayment, Profile), then pick the top family and phrase it from its leading feature.

17. **§3.2 baselines:**
    - The synthetic income is multiplicative weekday × festival × noise, so the "MA-28 × weekday profile" baseline is close to the true generating process and may **beat TimesFM**.
    - Be ready to report that honestly ("TimesFM ≈ the best tuned baseline at zero tuning effort; its value is zero-shot robustness and calibrated quantiles").
    - Don't pitch "beats MA-90" as the headline: MA-90 is a straw man.

18. **§3.1 covariates:**
    - XReg is a **linear** model added equally to every quantile (`quantile + xreg[..., None]` in the source). It shifts the fan but doesn't widen it for festivals, and it treats multiplicative uplifts as additive.
    - Consider forecasting `log1p(inflow)` when using XReg.
    - The fallback adjustment layer is the better 48 h choice; make it the default.

19. **§3.3 conformal:** Calibrate on pre-loan rolling origins, then apply to tenure forecasts. Don't calibrate on the same tenure residuals that feed the risk features, or that feature leaks.

---

## Minor / nits

- **Rate wording.** "24% APR" is used as a nominal daily-reducing rate; the effective annual rate is ~27.1%. RBI "APR" in the KFS includes fees. Say "24% p.a. interest, reducing balance" and compute the APR including the processing fee.
- **EDI at the sanctioned amount.** After the limit cut, Ramesh's EDI at ₹1.55L is **₹478**: floor ₹119, cap ₹956. All demo bars should use the sanctioned amount, not ₹617. The brief's "today's repayment ₹250" fits (≥ floor). Derive the "68/100" score rather than hard-coding it.
- **Collection days.** 365 collection days assumes collection on Sundays and holidays. Make collection days a config knob.
- **Soundbox line.** The optional "आज का भुगतान सफल रहा" ("today's payment was successful") still tells bystanders there is a repayment. Drop it, or keep it in-app only. Add a time window (no loan messages outside roughly 8am–7pm, mirroring RBI recovery-contact norms; not verified for Soundbox). Also add an opt-out.
- **Malayalam.** The brief's §8 says Hindi + Malayalam. The plan's switch to Telugu is right for a Hyderabad story; say so on the slide in case a judge reads the brief.
- **Version pinning.** `pip install timesfm[torch]` now installs **3.0.2**, which still exports `TimesFM_2p5_200M_torch`. Pin `timesfm[torch]==3.0.2`; Python ≥ 3.10 is required.
- **Lender sanction step (§6.6).** "Request AA consent" in the High band is good. Add "Approve / Reject / Review" buttons on the limit card; the brief's journey step 5 is the lender sanctioning the loan.
- **Config contents (§0).** `config.py` should also hold collection days, the K trigger, the label definition and the behavioural-hazard parameters (C2).
- **Ablation (§6 TODO).** The forecast-feature ablation should compare TimesFM-derived features against MA-baseline-derived features, not just "with" vs "without". Otherwise you show forecasts help, not that *TimesFM* helps.

---

## Verified technical facts

| Claim in plan | Status | Source |
|---|---|---|
| Class `timesfm.TimesFM_2p5_200M_torch.from_pretrained("google/timesfm-2.5-200m-pytorch")` | **Confirmed** (also takes `torch_compile=True` by default) | https://huggingface.co/google/timesfm-2.5-200m-pytorch ; https://github.com/google-research/timesfm/blob/master/src/timesfm/__init__.py |
| `ForecastConfig(max_context, max_horizon, normalize_inputs, use_continuous_quantile_head, force_flip_invariance, infer_is_positive, fix_quantile_crossing)` | **Confirmed.** Further fields: `per_core_batch_size` (default 1!), `return_backcast`, `output_quantiles`, `window_size` (unimplemented) | https://github.com/google-research/timesfm/blob/master/src/timesfm/configs.py |
| `model.forecast(horizon=30, inputs=[...])` → `(point, quant)` | **Confirmed.** `point` = `full_forecast[..., 5]`, i.e. the **median (P50)**, not the mean | https://github.com/google-research/timesfm/blob/master/src/timesfm/timesfm_2p5/timesfm_2p5_torch.py |
| quant shape `(n, 30, 10)`; index 0 = mean; 1..9 = P10..P90; P40 = `[..., 4]` | **Confirmed.** The HF card says "mean, then 10th to 90th quantiles"; the source comment calls index 0 "point head output". P40 = index 4 is correct | HF card above; configs.py `DEFAULT_QUANTILES` comment |
| `infer_is_positive` clips negatives | **Partly.** It clamps output ≥ 0 only if **all** inputs are ≥ 0 (true for sales) | torch source above |
| `forecast_with_covariates` exists for 2.5 | **Confirmed** (`dynamic_numerical/categorical`, `static_*`, `xreg_mode` = "xreg + timesfm" or "timesfm + xreg", `ridge`) | https://github.com/google-research/timesfm/blob/master/src/timesfm/timesfm_2p5/timesfm_2p5_base.py |
| Needs `return_backcast=True` | **Confirmed.** It raises a ValueError otherwise; this also changes plain `forecast()` output (C6) | base.py above |
| Needs `timesfm[xreg]` | **Confirmed.** The extra exists (`jax`, `scikit-learn`); `xreg-cuda` for GPU. Not mentioned in the README | https://github.com/google-research/timesfm/blob/master/pyproject.toml |
| Context limit | **Confirmed:** `max_context + max_horizon ≤ 16384`; context must be a multiple of 32, horizon a multiple of 128 (auto-rounded) | torch source; README |
| CPU feasible for 2,000 × weekly origins | **Unverified (estimated).** ~1–3 h on CPU at ctx 1024 with flip on; no MPS support. Measure in the spike | torch source (device selection) |
| TimesFM 2.5 is the latest | **Wrong / outdated.** TimesFM 3.0 is out (Aug 2026), but its weights are **non-commercial**. 2.5 weights are Apache-2.0, a good reason to stay on 2.5 | https://github.com/google-research/timesfm |
| PyPI package | `timesfm` latest = 3.0.2 (includes the 2.5 classes) | https://pypi.org/project/timesfm/ |
| RBI (Digital Lending) Directions, 2025 (8 May 2025); repayment directly to RE account, no LSP pass-through or pool account | **Confirmed**, para 9(ii)–(iii) | https://www.rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=12848 |
| PA-only entities outside the Directions; a PA acting as LSP must comply | **Confirmed**, footnote 1 | same |
| Settlement sweep by Paytm (PA + LSP) is compliant | **Unverified / grey.** No explicit PA carve-out in para 9; only industry readings | https://www.cashfree.com/blog/rbi-faqs-on-digital-lending-guidelines/ |
| Cooling-off period (Board-set, min 1 day), exit by paying principal + proportionate APR | **Confirmed**, para 10 | DL Directions above |
| Nodal grievance officer for RE and LSP | **Confirmed**, para 11 | same |
| DLG cap 5% of the portfolio disbursed | **Confirmed**, para 23 (not in the plan) | same |
| KFS with APR computation + amortisation schedule (Annex B/C), all retail and MSME term loans from 1 Oct 2024 | **Confirmed** (Annex field layout not read) | https://www.rbi.org.in/scripts/FS_Notification.aspx?Id=12663 |
| No penal interest; penal charges reasonable, not capitalised, disclosed in KFS | **Confirmed** (circular 18 Aug 2023) | https://www.rbi.org.in/scripts/FS_Notification.aspx?Id=12527 |
| UPI AutoPay variable-amount mandate | **Confirmed:** variable amount allowed subject to a cap and a customer-set max; pre-debit notification ≥ 24 h; AFA-free ≤ ₹15,000/txn (RBI E-mandate Framework, 21 Apr 2026). Daily frequency for UPI **not verified** | https://www.rbi.org.in/Scripts/FS_Notification.aspx?Id=13374 |
| Paytm merchant loans collect daily from settlement; UPI AutoPay set up as well | **Confirmed** (secondary sources) | https://paisabazaar.com/business-loan/paytm ; https://paytm.com/blog/loan/merchant-loan/upi-autopay-for-merchants |
| Post-alert concession = restructuring | **Unverified** (from memory of the RBI prudential framework). Confirm with lender legal | — |
| EDI ₹2L / 24% / 365 daily reducing ≈ ₹617 | **Confirmed:** ₹616.51; factor 0.0030825; total paid ₹2,25,025 | computed |
| ₹2,400 × 20% → ≈ ₹1.55L | **Confirmed** arithmetically (₹1,55,716), but **contradicted** by the plan's own haircut and policy cap (C3) | computed |

---

## Missing from the plan vs the problem statement

1. **Operating costs** in the limit (brief §Component 2 "Important"): only a FOIR proxy is used (Important #3).
2. **Lender decision UI**: Approve / Adjust within contract / Alert / Human review (brief architecture and journey step 5). The plan only recommends.
3. **"Adjust eligible schedule within contract" after an alert** (brief §9 money shot): the plan doesn't say which adjustment is allowed post-alert, and should keep it non-restructuring (Important #5).
4. **Merchant app screen**: the Soundbox says "see Paytm app", but the mock app screen is P2. Make a static P1 card, otherwise the voice message points nowhere.
5. **Weekly schedule shown to the merchant in advance** is in the text but has no UI or TODO. It is also what the 24 h AutoPay pre-debit notification needs.
6. **Bureau data** is a static synthetic score only. Fine, but bureau obligations should feed the limit engine (Important #2).
7. **Malayalam** (brief §8 step 6) was dropped to P2. Deliberate; flag it on the slide.

Everything else from the brief (quantile forecasts, MA-90 baseline, MAE/RMSE/pinball/coverage, ROC-AUC/KS/precision/recall/FPR/lead time, SHAP, 4 dashboard sections, early-warning timeline, the 7-step demo, the side-by-side) is covered.

---

## Recommended cuts / reprioritisation for 48 h

**Cut or demote:**
- XReg covariates → P2. Use the adjustment layer only.
- Conformal calibration → keep it, but as one function on P40 only.
- Multi-seed backtest → P2.
- Fairness check, PD calibration, Malayalam → P2 (already).
- Rolling TimesFM for all 2,000 → do it for 500–800 merchants. Run the rest of the portfolio ledger on the MA-28 × weekday baseline and say so.
- Store types: kirana plus one other is enough.

**Pull forward:**
- The policy-neutral backtest metrics and behavioural hazard (C1, C2), designed by hour 8, before anyone codes the backtest.
- A pluggable forecaster interface (C5), so the risk work isn't blocked on TimesFM.
- A **time scrubber** in the dashboard (day slider or "play"), so the Day 1 → 7 → 12 → 14 → 15 timeline actually animates.
- **3 precomputed shock presets** (diversion, distress, both) as the primary demo path, with live re-compute as the bonus.

**Single biggest risk to the demo:** the live shock path (rolling TimesFM re-forecasts + ledger + LightGBM + SHAP for Ramesh) on a CPU laptop with torch.compile warm-up, in front of judges. Make precomputed presets the default and the live run the optional encore. Close behind it, as a *story* risk: running the fixed-vs-flex backtest at hour 30 and finding flex doesn't win, or wins only by definition. Prototype the C1/C2 ledger on 50 merchants by hour 10.

---

## Demo / story notes

- **Side-by-side.** Under a sustained decline or diversion, the two sides will look similar on dues (correctly, after C4). Make the contrast about **time**: "Traditional: first missed EDI on day 19, flagged at 30 DPD on day 49. Galla: High alert on day 12, lender reviewed on day 14, before any missed payment." Show the merchant's **post-repayment cash** on bad days (fixed EDI takes ~80% of a ₹600 day), not only the due bars.
- **Where flex shines.** Use a second, 20-second clip of a **seasonal-volatile** merchant (monsoon dip + Diwali spike). Fixed EDI squeezes in July; flex lowers dues, catches up in October, and still matures on day N with zero residual.
- **Limit beat.** "Asked ₹2L → recommended ₹X, binding constraint = …" is great. Make sure X comes from the code (C3).
- **Soundbox.** Handling is good: the neutral line, detail in-app only. Play the clip in the dashboard *and* show the in-app card it points to. Mention the 24 h pre-notification timing.
- **Confusing moment to avoid.** A score of "78/100" next to a percentile definition. Show a band (Low/Medium/High) plus the top-3 family reasons, with the number small.

---

## Top 5 judge questions + suggested answers

1. **"Isn't flex just letting merchants pay less? Who absorbs the shortfall?"**
   Daily dues re-amortise the actual balance over the remaining days, so the merchant can't pay less in total. The rate and maturity are fixed and the floor and cap are disclosed in the KFS. Slow days are recovered on good days within the cap. Anything unpaid at maturity is overdue in the normal way. The backtest shows collections NPV and balance at maturity, not just arrears.

2. **"Why do you need TimesFM? Just take 15% of each day's settlement, like a merchant cash advance."**
   Three reasons. Sizing the limit needs a forward view. UPI AutoPay requires the debit amount to be notified 24 h ahead, so you need tomorrow's number before tomorrow's sales. And the forecast-vs-actual gap is our strongest early-warning signal. We also benchmarked a %-of-settlement policy as a third arm. (Add this arm to the backtest. It's cheap and judges will love it.)

3. **"How do you know it's diversion and not decline? And can't merchants game flex by moving to PhonePe?"**
   We don't claim it: the reason code says "pattern consistent with", and High triggers an Account Aggregator consent request plus human review, never a penalty. Diversion can't lower dues, because the schedule's level is set by the outstanding balance; only the intra-week shape follows the forecast.

4. **"Your data is synthetic, so the AUC means nothing?"**
   Correct for absolute numbers. Labels come from a ledger driven by hidden true income, the features are only what Paytm can observe, and we report on currently-performing accounts with a grouped, out-of-time split and a rule baseline at the same alert volume. What we're demonstrating is the mechanism and the lead time, plus a pipeline ready to retrain on Paytm's real repayment history.

5. **"Is this RBI-compliant? Who's the lender? Where does the money flow?"**
   The bank or NBFC underwrites, approves the limit and schedule, and receives repayments directly into its own account (DL Directions 2025, para 9). Paytm is the LSP providing decision support, with the KFS showing APR and the flex rule plus min/max cost, and no penal interest. Collection is a split settlement or variable UPI AutoPay up to a customer-set max with a 24 h pre-debit notice. The exact structure is to be validated with the lender's legal team; we say "designed for" compliance, not "certified". Also: why TimesFM 2.5 and not 3.0? The 2.5 weights are Apache-2.0 and commercially usable; 3.0's are non-commercial.
