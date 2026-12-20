"""Mock API JSON for frontend work before export.py exists (hour 2 contract freeze).

Ledgers, limits and contracts come from the real loan engine; income series, risk scores and
portfolio numbers are hand-shaped placeholders.
# ponytail: throwaway — delete once export.py writes data/api/*.json from the real pipeline.

Run: .venv/bin/python mock_api.py   → frontend/src/mock/*.json
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

import config as C
import loan

OUT = Path(__file__).parent / "frontend" / "src" / "mock"
ORIGIN = pd.Timestamp("2025-02-25")
SHOCK = 120                     # loan day the Paytm QR drop starts (late June, monsoon)
N, POST = C.TENURE_DAYS, C.POST_MATURITY_DAYS
rng = np.random.default_rng(C.SEED)


def pattern(dates, monsoon_depth):
    d = pd.DatetimeIndex(dates)
    weekday = np.array([0.95, 0.9, 0.9, 0.95, 1.0, 1.1, 1.2])[d.day_of_week]
    month_start = np.where(d.day <= 7, 1.12, np.where(d.day >= 22, 0.92, 1.0))
    monsoon = np.where(d.month.isin([7, 8]), 1 - monsoon_depth, np.where(d.month == 6, 1 - monsoon_depth / 2, 1.0))
    diwali = np.where((d.month == 10) & (d.day >= 15) | (d.month == 11) & (d.day <= 3), 1.35, 1.0)
    return weekday * month_start * monsoon * diwali


hist_dates = pd.date_range(ORIGIN - pd.Timedelta(days=365), periods=365)
loan_dates = pd.date_range(ORIGIN, periods=N + POST)
noise_h = rng.lognormal(0, 0.12, 365)
noise_l = rng.lognormal(0, 0.12, N + POST)
history_qr = 2800 * pattern(hist_dates, 0.35) * noise_h     # last year's monsoon dip is visible
expected = 2800 * pattern(loan_dates, 0.35)                 # what a good forecaster expects


def scenario_series(name):
    t = np.arange(N + POST)
    depth = 0.45 if name == "seasonal" else 0.15
    total = 2800 * pattern(loan_dates, 0.15) * noise_l / 0.55  # total sales; Paytm QR ≈ 55% of it
    share = np.full(N + POST, 0.55)
    after = t >= SHOCK
    if name == "seasonal":
        total = 2800 * pattern(loan_dates, 0.45) * noise_l / 0.55
    elif name == "decline":
        total = np.where(after, total * np.maximum(0.55, 1 - 0.012 * (t - SHOCK)), total)
    elif name.startswith("switch"):
        share = np.where(after, 0.55 * np.maximum(0.55, 1 - 0.03 * (t - SHOCK)), share)
        total = total * np.where(after, 1.03, 1.0)
    qr = total * share
    other = total - qr
    planned = 2800 / 0.55 * pattern(loan_dates, depth)      # sales the merchant plans stock around
    opex = 0.85 * (0.25 * planned[:N].mean() + 0.75 * planned)  # 25% fixed (rent, wages), 15% margin
    return qr, other, opex


def forecaster(qr):
    def fc(t, h, seen=None):
        ratio = 1.0
        if t >= 14:
            ratio = np.clip(qr[t - 14:t].mean() / expected[t - 14:t].mean(), 0.3, 1.3)
        return 0.88 * expected[t:t + h] * ratio
    return fc


def ledger_rows(df, opex):
    out = []
    for r in df.itertuples():
        out.append({
            "t": r.t, "date": loan_dates[r.t].strftime("%Y-%m-%d"), "qr": round(r.qr),
            "due": round(r.due), "collected": round(r.collected), "sweep": round(r.sweep),
            "autopay": round(r.autopay), "bounce": bool(r.bounce), "overdue": round(r.overdue),
            "dpd": int(r.dpd), "paidCum": round(r.paid_cum), "refPaidCum": round(r.ref_paid_cum),
            "lag": round(r.lag), "cashLeft": round(r.buffer), "squeeze": bool(r.squeeze),
        })
    return out


def risk_track(name):
    """Hand-shaped risk path per future (placeholder for LightGBM + signal rules)."""
    rows = []
    for t in range(N):
        d = t - SHOCK
        score, signal, reasons = 18 + 4 * np.sin(t / 9), "none", []
        if name == "seasonal" and 0 <= d < 75:
            score, signal = 26, "seasonal"
            reasons = ["Paytm income 38% below 90-day average — in line with last year's monsoon",
                       "Repayments on schedule"]
        elif name == "decline" and d >= 0:
            score = min(92, 20 + 4.8 * d)
            signal = "decline" if d >= 5 else "none"
            reasons = ["Paytm QR income down 41% vs 90-day average, below the expected range",
                       "Fewer customers and smaller bills",
                       "2 auto-debit bounces in 14 days"]
        elif name.startswith("switch") and d >= 0:
            score = min(55, 20 + 3.5 * d)
            signal = "channel_shift" if d >= 6 else "none"
            reasons = ["Paytm QR income down 44% vs 90-day average",
                       "Fewer customers paying via Paytm, bill size steady — pattern consistent with a "
                       "switch to another QR (not confirmed)",
                       "Repayments still on time"]
            if name == "switch_aa" and d >= 16:
                score, signal = 24, "resolved_aa"
                reasons = ["Bank credits (with consent) stable at ₹5,100/day — total income unchanged",
                           "Paytm's share of payments fell; no action needed"]
        band = "High" if score >= C.BAND_HIGH else "Medium" if score >= C.BAND_MEDIUM else "Low"
        rows.append({"t": t, "date": loan_dates[t].strftime("%Y-%m-%d"), "score": round(float(score)),
                     "band": band, "signal": signal, "reasons": reasons[:3]})
    return rows


def ev(t, kind, label):
    return {"t": int(t), "date": loan_dates[int(t)].strftime("%Y-%m-%d"), "kind": kind, "label": label}


def alerts(risk, fixed_df):
    galla = [ev(0, "normal", "Loan disbursed — income and repayments normal")]
    med = next((r["t"] for r in risk if r["band"] != "Low"), None)
    high = next((r["t"] for r in risk if r["band"] == "High"), None)
    if med is not None:
        galla.append(ev(med, "medium", "Medium risk — Paytm income below forecast"))
    if high is not None:
        galla += [ev(high, "high", "High risk — income decline confirmed by several signals"),
                  ev(high + 2, "lender_notified", "Lender reviewer assigned"),
                  ev(high + 3, "merchant_informed", "Merchant gets a private app/SMS message with options")]
    elif med is not None and risk[med]["signal"] in ("channel_shift", "none"):
        galla.append(ev(med + 4, "aa_requested", "Lender requests bank-data consent (AA)"))
    resolved = next((r["t"] for r in risk if r["signal"] == "resolved_aa"), None)
    if resolved is not None:
        galla.append(ev(resolved, "aa_resolved", "Bank data shows total income stable — back to Low"))
    today = [ev(0, "normal", "Loan disbursed")]
    miss = fixed_df.index[(fixed_df["overdue"] > 1) & (fixed_df["t"] < N)]
    if len(miss):
        today.append(ev(miss[0], "first_missed", "First missed instalment — collections call"))
    dpd30 = fixed_df.index[fixed_df["dpd"] >= C.DPD_EVENT]
    if len(dpd30):
        today.append(ev(dpd30[0], "dpd30", "30 days past due — account flagged"))
    return {"today": today, "galla": sorted(galla, key=lambda e: e["t"])}


def merchant_view(flex_df, c, day):
    weeks = []
    for w in range(13):
        s = day + 1 + 7 * w
        if s >= N:
            break
        weeks.append({"weekStart": loan_dates[s].strftime("%Y-%m-%d"),
                      "expectedDue": round(float(flex_df["due"].iloc[s:s + 7].sum()))})
    tomorrow = round(float(flex_df["due"].iloc[day + 1]))
    return {
        "tomorrowDue": tomorrow,
        "nextWeeks": weeks,
        "sms": (f"Galla: Kal ka bhugtan ₹{tomorrow} (minimum ₹{c['floor']:.0f}, maximum ₹{c['cap']:.0f}). "
                f"Kul rashi wahi: ₹{c['total']:,.0f}. Details Paytm app mein."),
        "shortfallRule": ("If today's Paytm money is less than today's due, we take what's there (never more "
                          "than half), and the rest is debited from your bank tomorrow. Nothing extra is added "
                          "to your total."),
        "whyChanged": "Sales are usually slower this time of year, so this week's dues are lower. "
                      "They go up again when sales pick up.",
    }


def bundle(name, label):
    lim = loan.limit(p40_level=2400, mean_qr=2800)
    c = loan.contract(lim["limit"])
    qr, other, opex = scenario_series(name)
    dfs = {}
    for policy in ("fixed", "flex"):
        dfs[policy] = loan.simulate(lim["limit"], qr, other, opex, forecaster(qr), policy=policy,
                                    level0=0.88 * expected[:30].mean(),
                                    hazard_mult=C.HAZARD_MULT if name == "decline" else 0,
                                    rng=np.random.default_rng(0))
    risk = risk_track(name)
    hist = history_qr[-180:]
    fc_dates = loan_dates[:30]
    p50 = expected[:30]
    forecast = [{"date": d.strftime("%Y-%m-%d"), "p10": round(0.72 * v), "p40": round(0.93 * v),
                 "p50": round(v), "p60": round(1.07 * v), "p90": round(1.3 * v), "actual": round(a)}
                for d, v, a in zip(fc_dates, p50, qr[:30])]
    aa = None
    if name == "switch_aa":
        aa = [{"date": loan_dates[t].strftime("%Y-%m-%d"), "aaCredits": round(qr[t] + other[t]),
               "paytmQr": round(qr[t])} for t in range(N)]
    return {
        "merchant": {"id": C.DEMO_MERCHANT, "name": "Ramesh Kirana Store", "city": "Hyderabad",
                     "storeType": "kirana", "vintageDays": 2190, "bureauScore": 742,
                     "qrProviders": ["Paytm", "PhonePe"]},
        "scenario": name, "scenarioLabel": label, "shockDay": None if name == "base" else SHOCK,
        "limit": {"requested": 200_000, **{k: lim[k] for k in ("decision", "limit", "binding", "reasons", "caps")},
                  "todayLimit": lim["today_limit"],
                  "merchantMessage": offer_msg(lim)},
        "contract": {"principal": c["principal"], "tenureDays": c["tenure_days"],
                     "originDate": ORIGIN.strftime("%Y-%m-%d"), "edi": round(c["edi"], 2),
                     "total": round(c["total"]), "floor": round(c["floor"]), "cap": round(c["cap"]),
                     "kRupees": round(c["k_rupees"]), "sweepCap": c["sweep_cap"],
                     "aprInclFee": round(c["apr_incl_fee"], 4)},
        "history": [{"date": d.strftime("%Y-%m-%d"), "qr": round(v)} for d, v in zip(hist_dates[-180:], hist)],
        "forecast": forecast,
        "festivals": [{"date": "2025-03-30", "name": "Ugadi"}, {"date": "2025-08-27", "name": "Ganesh Chaturthi"},
                      {"date": "2025-10-20", "name": "Diwali"}],
        "ledger": {p: ledger_rows(dfs[p], opex) for p in dfs},
        "risk": risk,
        "alerts": alerts(risk, dfs["fixed"]),
        "aa": aa,
        "merchantView": merchant_view(dfs["flex"], c, SHOCK + 14),
    }


def inr(x):
    """₹ with Indian digit grouping: 155000 -> ₹1,55,000."""
    s = str(int(round(x)))
    head, tail = s[:-3], s[-3:]
    while len(head) > 2:
        tail = head[-2:] + "," + tail
        head = head[:-2]
    return "₹" + (head + "," + tail if head else tail)


def offer_msg(l):
    if l["decision"] == "approve":
        return f"Approved: {inr(l['limit'])} at {inr(l['edi'])} a day."
    return (f"We can offer {inr(l['limit'])}. Your daily Paytm income supports about {inr(l['edi'])} a day "
            f"in repayments; {inr(l['caps']['amount requested'])} would need "
            f"{inr(loan.edi(l['caps']['amount requested']))} a day.")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    labels = {"base": "Base", "seasonal": "A · Seasonal dip", "decline": "B · Genuine decline",
              "switch": "C · Healthy QR switch", "switch_aa": "C · After bank-data consent"}
    for name, label in labels.items():
        (OUT / f"ramesh_{name}.json").write_text(json.dumps(bundle(name, label)))

    stacked = loan.limit(p40_level=2600, mean_qr=3000, active_daily_loans=2, bureau_obligations=900,
                         bureau_score=700)
    apps = [
        ("M0000", "Ramesh Kirana Store", "Hyderabad", "kirana", 200_000, 2800, 2400, 0, loan.limit(2400, 2800)),
        ("A0102", "Anil Mobile Point", "Lucknow", "kirana", 250_000, 3000, 2600, 2, stacked),
        ("A0107", "Lakshmi Bakes", "Kochi", "food", 100_000, 2600, 2300, 0,
         loan.limit(2300, 2600, store_type="food", requested=100_000)),
        ("A0115", "Gurpreet Dhaba", "Ludhiana", "food", 500_000, 9000, 8100, 0,
         loan.limit(8100, 9000, store_type="food", requested=500_000)),
    ]
    msgs = {"decline": "We can't offer a new loan now: your existing daily loan payments already use the room in "
                       "your sales. You can ask for a human review, or reapply after closing one loan."}
    (OUT / "applications.json").write_text(json.dumps([
        {"id": i, "name": n, "city": c, "storeType": s, "requested": req, "meanQr": mq, "p40Level": p40,
         "activeDailyLoans": al,
         "limit": {"requested": req, "decision": l["decision"], "limit": l["limit"], "todayLimit": l["today_limit"],
                   "binding": l["binding"], "reasons": l["reasons"], "caps": l["caps"],
                   "merchantMessage": msgs.get(l["decision"], offer_msg(l))}}
        for i, n, c, s, req, mq, p40, al, l in apps]))

    names = [("M0000", "Ramesh Kirana Store", "Hyderabad", 155000, 88, "High", "decline",
              "Paytm QR income down 41% vs 90-day average", 3, 2, "Priya (credit)"),
             ("M0412", "Sai Ganesh General Stores", "Hyderabad", 120000, 74, "High", "decline",
              "3 auto-debit bounces in 14 days", 1, 6, None),
             ("M1033", "Noor Tea Point", "Hyderabad", 40000, 52, "Medium", "channel_shift",
              "Fewer customers via Paytm, bill size steady", 0, 4, None),
             ("M0288", "Shree Textiles", "Jaipur", 300000, 47, "Medium", "channel_shift",
              "Paytm share of payments fell 35%", 0, 9, "Arjun (risk)"),
             ("M1550", "Hardware Hub", "Bhopal", 200000, 44, "Medium", "decline",
              "Income below forecast for 3 weeks", 0, 12, None),
             ("M0907", "Onam Sweets", "Kochi", 90000, 31, "Low", "seasonal",
              "Monsoon dip in line with last year", 0, None, None)]
    (OUT / "merchants.json").write_text(json.dumps([
        {"id": i, "name": n, "city": c, "storeType": "kirana", "loanAmount": a, "score": s, "band": b,
         "signal": sig, "topReason": r, "dpd": dpd, "daysSinceAlert": dsa, "owner": o}
        for i, n, c, a, s, b, sig, r, dpd, dsa, o in names]))

    (OUT / "portfolio.json").write_text(json.dumps({
        "kpis": [{"label": "Disbursed at equal loss rate", "value": "+18%", "hint": "Galla vs today's rule (mock)"},
                 {"label": "Loss rate", "value": "3.1% → 2.2%", "hint": "mock"},
                 {"label": "Defaults flagged ≥14 days early", "value": "71%", "hint": "mock"},
                 {"label": "Alerts / 100 merchants / month", "value": "4.2", "hint": "mock"},
                 {"label": "Contribution per loan", "value": "₹1,940", "hint": "hypothetical fees (mock)"}],
        "policyComparison": [
            {"metric": "Merchant stress days per loan", "fixed": 31, "flex": 6, "unit": "days", "better": "lower"},
            {"metric": "Auto-debit bounces per loan", "fixed": 4.1, "flex": 1.2, "unit": "", "better": "lower"},
            {"metric": "Unpaid at maturity + 90 d", "fixed": 3.1, "flex": 2.2, "unit": "% of book", "better": "lower"},
            {"metric": "Clean completions", "fixed": 88, "flex": 93, "unit": "%", "better": "higher"},
            {"metric": "Lender NPV gap (cost of same-total)", "fixed": 0, "flex": 0.7, "unit": "% of loan",
             "better": "lower"}],
        "underwriting": [
            {"metric": "Approval rate", "today": 61, "galla": 68, "unit": "%", "better": "higher"},
            {"metric": "₹ disbursed", "today": 182, "galla": 214, "unit": "₹ Cr (2,000 merchants)", "better": "higher"},
            {"metric": "Loss rate", "today": 3.1, "galla": 2.2, "unit": "%", "better": "lower"}],
        "byArchetype": [
            {"archetype": "Stable", "fixedLossRate": 0.8, "flexLossRate": 0.7, "flaggedEarly": 0},
            {"archetype": "Seasonal-volatile", "fixedLossRate": 6.2, "flexLossRate": 2.1, "flaggedEarly": 40},
            {"archetype": "Genuine decline", "fixedLossRate": 21.0, "flexLossRate": 19.5, "flaggedEarly": 78},
            {"archetype": "Healthy channel shift", "fixedLossRate": 2.0, "flexLossRate": 1.4, "flaggedEarly": 5},
            {"archetype": "Over-leveraged", "fixedLossRate": 24.0, "flexLossRate": 22.0, "flaggedEarly": 70}],
        "risk": [{"metric": "ROC-AUC (performing accounts)", "value": 0.81, "note": "mock"},
                 {"metric": "PR-AUC", "value": 0.19, "note": "base rate 1.6% (mock)"},
                 {"metric": "Median lead time", "value": 23, "note": "days (mock)"}],
        "assumptions": {"sourcingFee": C.SOURCING_FEE, "collectionFee": C.COLLECTION_FEE, "dlgCap": C.DLG_CAP,
                        "reviewCostPerAlert": C.REVIEW_COST_PER_ALERT, "techCostPerLoan": C.TECH_COST_PER_LOAN},
        "synthetic": True}))
    print("wrote", sorted(p.name for p in OUT.glob("*.json")))


if __name__ == "__main__":
    main()
