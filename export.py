"""Write the API JSON (frontend/src/api/types.ts contract) from the real pipeline outputs.

Needs: data_gen.py → forecast.py → backtest.py → risk.py outputs.
  .venv/bin/python export.py   → data/api/*.json   (api.py serves these instead of the mocks)
"""
import json
import zlib
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

import config as C
import data_gen as G
import forecast as F
import loan
import risk as R

ROOT = Path(__file__).parent
DATA, OUT = ROOT / "data", ROOT / "data" / "api"
ASOF_DAY = 620                       # demo "today" for the queue: 2025-09-12, every loan active
SCENARIOS = {"base": "Base", "seasonal": "A · Seasonal dip", "decline": "B · Genuine decline",
             "switch": "C · Healthy QR switch", "switch_aa": "C · After bank-data consent"}
WHY = {"seasonal": "Sales are usually slower this time of year, so this week's dues are lower. "
                   "They go up again when sales pick up.",
       "none": "Your dues follow your expected Paytm sales: lower on slow days, higher on busy days."}
# Telugu copy for the Hyderabad demo merchant (machine-drafted: have a native speaker check before use).
WHY_TE = {"seasonal": "ఈ సమయంలో సాధారణంగా అమ్మకాలు తక్కువగా ఉంటాయి, అందుకే ఈ వారం బాకీ తక్కువ. "
                      "అమ్మకాలు పెరిగినప్పుడు మళ్లీ పెరుగుతుంది.",
          "none": "మీ బాకీ మీ అంచనా Paytm అమ్మకాలను అనుసరిస్తుంది: నెమ్మది రోజుల్లో తక్కువ, రద్దీ రోజుల్లో ఎక్కువ."}
SHORTFALL_TE = ("ఈ రోజు Paytm డబ్బు ఈ రోజు బాకీ కంటే తక్కువ ఉంటే, ఉన్నదే తీసుకుంటాం (సగానికి మించి ఎప్పుడూ కాదు); "
                "మిగతాది రేపు మీ బ్యాంక్ నుండి డెబిట్ అవుతుంది. మీ మొత్తానికి అదనంగా ఏమీ కలపబడదు.")
SHORTFALL = ("If today's Paytm money is less than today's due, we take what's there (never more than half), "
             "and the rest is debited from your bank tomorrow. Nothing extra is added to your total.")


def date(day):
    return G.DATES[int(day)].strftime("%Y-%m-%d")


def inr(x):
    """₹ with Indian digit grouping: 155000 -> ₹1,55,000."""
    sign, s = ("−" if x < 0 else ""), str(abs(int(round(x))))
    head, tail = s[:-3], s[-3:]
    while len(head) > 2:
        tail, head = head[-2:] + "," + tail, head[:-2]
    return sign + "₹" + (head + "," + tail if head else tail)


NAMES = {"kirana": (["Sai Ganesh", "Lakshmi", "Shree Balaji", "New Raj", "Annapurna", "Krishna", "Om Sai",
                     "Mahalaxmi", "Jai Hind", "Sri Venkateswara", "Ganga", "Patel"],
                    ["General Stores", "Kirana", "Provision Store", "Super Mart", "Traders", "Daily Needs"]),
         "food": (["Noor", "Annapurna", "Hotel Saravana", "Sharma", "Ruchi", "Gupta", "Udupi", "Kerala"],
                  ["Tea Point", "Tiffins", "Sweets", "Bhojanalaya", "Bakery", "Fast Food"])}


def name(mid, store_type, given=None):
    if isinstance(given, str):
        return given
    a, b = NAMES[store_type]
    h = zlib.crc32(mid.encode())
    return f"{a[h % len(a)]} {b[(h // 7) % len(b)]}"


# --------------------------------------------------------------------------- loading
class World:
    def __init__(self, source="timesfm"):
        self.m = pd.read_parquet(DATA / "merchants.parquet").set_index("merchant_id", drop=False)
        self.obs = pd.read_parquet(DATA / "daily.parquet")
        self.hid = pd.read_parquet(DATA / "hidden.parquet", columns=["merchant_id", "day", "aa_credits_raw"])
        self.bt = pd.read_parquet(DATA / "backtest.parquet")
        self.led = pd.read_parquet(DATA / "ledgers.parquet")
        self.risk = pd.read_parquet(DATA / "risk_daily.parquet")
        self.fc = F.load(source)
        self.fx = F.index(self.fc)
        self.booster = lgb.Booster(model_file=str(ROOT / "models" / "risk.txt"))
        self.metrics = json.loads((ROOT / "reports" / "risk_metrics.json").read_text())
        self.og = self.obs.groupby("merchant_id")
        self.hg = self.hid.groupby("merchant_id")
        self.lg = self.led.groupby(["merchant_id", "arm"])
        self.rg = self.risk.groupby("merchant_id")
        self.uw = self.bt.drop_duplicates("merchant_id").set_index("merchant_id")


# --------------------------------------------------------------------------- pieces
def limit_decision(w, mid):
    s, u = w.m.loc[mid], w.uw.loc[mid]
    lim = loan.limit(u.p40_level, u.mean_qr, s.store_type, s.bureau_obligations, s.bureau_score,
                     s.vintage_days, s.active_daily_loans, s.inquiries_30d)
    req = C.REQUESTED_DEFAULT
    if lim["decision"] == "decline":
        msg = ("We can't offer a new loan now: " + lim["reasons"][0] + ". You can ask for a human review"
               + (", or reapply after closing one loan." if s.active_daily_loans else "."))
    elif lim["decision"] == "reduce":
        msg = (f"We can offer {inr(lim['limit'])}. Your daily Paytm income supports about {inr(lim['edi'])} a day "
               f"in repayments; {inr(req)} would need {inr(loan.edi(req))} a day.")
    else:
        msg = f"Approved: {inr(lim['limit'])} at {inr(lim['edi'])} a day."
    return {"requested": req, "decision": lim["decision"], "limit": lim["limit"],
            "todayLimit": lim["today_limit"], "binding": lim["binding"], "reasons": lim["reasons"],
            "caps": lim["caps"], "merchantMessage": msg}


def ledger_rows(df):
    return [{"t": int(r.t), "date": date(r.day), "qr": round(r.qr), "due": round(r.due),
             "collected": round(r.collected), "sweep": round(r.sweep), "autopay": round(r.autopay),
             "bounce": bool(r.bounce), "overdue": round(r.overdue), "dpd": int(r.dpd),
             "paidCum": round(r.paid_cum), "refPaidCum": round(r.ref_paid_cum), "lag": round(r.lag),
             "cashLeft": round(r.buffer), "squeeze": bool(r.squeeze)} for r in df.itertuples()]


def risk_rows(w, mid):
    r = w.rg.get_group(mid).sort_values("t")
    reasons = R.explain(w.booster, r)
    return r, [{"t": int(x.t), "date": date(x.day), "score": int(round(x.score)), "band": x.band,
                "signal": x.signal, "reasons": rs} for x, rs in zip(r.itertuples(), reasons)]


def first(series_t, mask):
    t = series_t[mask]
    return int(t.iloc[0]) if len(t) else None


def ev(d0, t, kind, label):
    return {"t": int(t), "date": date(d0 + t), "kind": kind, "label": label}


def alerts(d0, r, fixed):
    galla = [ev(d0, 0, "normal", "Loan disbursed — income and repayments normal")]
    med = first(r.t, r.band != "Low")
    high = first(r.t, r.band == "High")
    shift = first(r.t, (r.signal == "channel_shift") & (r.band != "Low"))
    resolved = first(r.t, r.signal == "resolved_aa")
    if med is not None:
        sig = r.set_index("t").signal.get(med, "none")
        galla.append(ev(d0, med, "medium", "Medium risk — " + (
            "Paytm income below forecast" if sig != "channel_shift" else "fewer customers paying via Paytm")))
    if high is not None:
        galla += [ev(d0, high, "high", "High risk — income decline confirmed by several signals"),
                  ev(d0, high + 2, "lender_notified", "Lender reviewer assigned"),
                  ev(d0, high + 3, "merchant_informed", "Merchant gets a private app/SMS message with options")]
    if shift is not None:
        galla.append(ev(d0, shift, "aa_requested", "Lender requests bank-data consent (AA)"))
    if resolved is not None:
        galla.append(ev(d0, resolved, "aa_resolved", "Bank data shows total income stable — back to Low"))
    today = [ev(d0, 0, "normal", "Loan disbursed")]
    miss = first(fixed.t, (fixed.overdue > 1) & (fixed.t < C.TENURE_DAYS))
    if miss is not None:
        today.append(ev(d0, miss, "first_missed", "First missed instalment — collections call"))
    d30 = first(fixed.t, fixed.dpd >= C.DPD_EVENT)
    if d30 is not None:
        today.append(ev(d0, d30, "dpd30", "30 days past due — account flagged"))
    return {"today": today, "galla": sorted(galla, key=lambda e: e["t"])}


def merchant_view(flex, c, day, signal):
    due = flex.set_index("t").due
    weeks = [{"weekStart": date(flex.day.iloc[0] + s), "expectedDue": round(float(due.loc[s:s + 6].sum()))}
             for s in range(day + 1, min(day + 1 + 7 * 13, C.TENURE_DAYS), 7)]
    tomorrow = round(float(due.get(day + 1, 0)))
    return {"tomorrowDue": tomorrow, "nextWeeks": weeks,
            "sms": (f"Galla: Kal ka bhugtan {inr(tomorrow)} (minimum {inr(c['floor'])}, maximum {inr(c['cap'])}). "
                    f"Kul rashi wahi: {inr(c['total'])}. Details Paytm app mein."),
            "shortfallRule": SHORTFALL, "whyChanged": WHY.get(signal, WHY["none"]),
            "te": {"sms": (f"Galla: రేపటి చెల్లింపు {inr(tomorrow)} (కనీసం {inr(c['floor'])}, గరిష్టం {inr(c['cap'])}). "
                           f"మీరు చెల్లించాల్సిన మొత్తం మారదు: {inr(c['total'])}. వివరాలు Paytm యాప్‌లో."),
                   "shortfallRule": SHORTFALL_TE, "whyChanged": WHY_TE.get(signal, WHY_TE["none"])}}


def bundle(w, mid, scenario="base", label="Base", shock=None, public_id=None):
    s = w.m.loc[mid]
    d0 = int(s.origin_day)
    o = w.og.get_group(mid)
    q = o.qr_inflow.to_numpy()
    fixed = w.lg.get_group((mid, "galla_fixed")).sort_values("t")
    flex = w.lg.get_group((mid, "galla_flex")).sort_values("t")
    lim = limit_decision(w, mid)
    c = loan.contract(lim["limit"])
    r, risk = risk_rows(w, mid)
    f0 = w.fx[(mid, 0)]
    view_day = (shock + 14) if shock else 60
    aa = None
    if s.aa_consent_day >= 0:
        raw = w.hg.get_group(mid).aa_credits_raw.to_numpy()
        aa = [{"date": date(d0 + t), "aaCredits": round(raw[d0 + t]), "paytmQr": round(float(flex.qr.iloc[t]))}
              for t in range(C.TENURE_DAYS)]
    fest = [{"date": d, "name": n} for n, ds in G.FESTIVALS.items() for d in ds
            if (n != "Onam" or G.CITIES[s.city][2]) and d0 <= (pd.Timestamp(d) - G.DATES[0]).days < d0 + C.TENURE_DAYS]
    return {
        "merchant": {"id": public_id or mid, "name": name(mid, s.store_type, s.get("name")), "city": s.city,
                     "storeType": s.store_type, "vintageDays": int(s.vintage_days), "bureauScore": int(s.bureau_score),
                     "qrProviders": ["Paytm", "PhonePe"] if "switch" in scenario else ["Paytm"]},
        "scenario": scenario, "scenarioLabel": label, "shockDay": shock,
        "limit": lim,
        "contract": {"principal": c["principal"], "tenureDays": c["tenure_days"], "originDate": date(d0),
                     "edi": round(c["edi"], 2), "total": round(c["total"]), "floor": round(c["floor"]),
                     "cap": round(c["cap"]), "kRupees": round(c["k_rupees"]), "sweepCap": c["sweep_cap"],
                     "aprInclFee": round(c["apr_incl_fee"], 4)},
        "history": [{"date": date(d), "qr": round(float(q[d]))} for d in range(d0 - 180, d0)],
        "forecast": [{"date": date(d0 + i), **{k: round(float(f0[i, j])) for j, k in enumerate(F.Q)},
                      "actual": round(float(flex.qr.iloc[i]))} for i in range(F.H)],
        "festivals": sorted(fest, key=lambda x: x["date"]),
        "ledger": {"fixed": ledger_rows(fixed), "flex": ledger_rows(flex)},
        "risk": risk,
        "alerts": alerts(d0, r, fixed),
        "aa": aa,
        "merchantView": merchant_view(flex, c, view_day, r.set_index("t").signal.get(view_day, "none")),
    }


# --------------------------------------------------------------------------- lists
def queue(w):
    """All Galla loans active on ASOF_DAY with their score that day."""
    rows = []
    act = w.risk[(w.risk.day == ASOF_DAY) & w.risk.merchant_id.str.startswith("M")
                 & (w.risk.dpd < C.DPD_EVENT)]      # DPD ≥ 30 is with collections, not early warning
    reasons = R.explain(w.booster, act, top=1)
    flagged = w.risk[(w.risk.day <= ASOF_DAY) & (w.risk.band != "Low")].groupby("merchant_id").day.min()
    for r, rs in zip(act.itertuples(), reasons):
        s, u = w.m.loc[r.merchant_id], w.uw.loc[r.merchant_id]
        alert = r.band != "Low"
        rows.append({"id": r.merchant_id, "name": name(r.merchant_id, s.store_type), "city": s.city,
                     "storeType": s.store_type, "loanAmount": int(u.galla_limit), "score": int(round(r.score)),
                     "band": r.band, "signal": r.signal, "topReason": rs[0] if rs and alert else None,
                     "dpd": int(r.dpd),
                     "daysSinceAlert": int(ASOF_DAY - flagged[r.merchant_id]) if alert else None,
                     "owner": None})
    rows.sort(key=lambda x: -x["score"])
    for x, owner in zip([x for x in rows if x["band"] == "High"], ["Priya (credit)", "Arjun (risk)"]):
        x["owner"] = owner
    return rows


def applications(w):
    mids = ["R_base", "A_anil"]
    uw = w.uw[w.uw.index.str.startswith("M")]
    for dec in ("approve", "decline", "reduce"):
        mids += list(uw[uw.galla_decision == dec].index[:2])
    out = []
    for mid in mids:
        s, u = w.m.loc[mid], w.uw.loc[mid]
        out.append({"id": "M0000" if mid == "R_base" else mid, "name": name(mid, s.store_type, s.get("name")),
                    "city": s.city, "storeType": s.store_type, "requested": C.REQUESTED_DEFAULT,
                    "meanQr": round(u.mean_qr), "p40Level": round(u.p40_level),
                    "activeDailyLoans": int(s.active_daily_loans), "limit": limit_decision(w, mid)})
    return out


# --------------------------------------------------------------------------- portfolio
def portfolio(w, q):
    import backtest as B
    res = w.bt
    pol = B.policy_table(res)
    uw = B.underwriting_table(res)
    arch = B.archetype_table(res)
    m = w.metrics
    t, g = uw.loc["today"], uw.loc["galla"]
    early = m["flagged_ge14_by_archetype"]          # cross-fit, out-of-sample (risk.evaluate)

    def contribution(book, collected, loss, alerts, loans):
        dlg = min(loss, C.DLG_CAP * book)
        return (C.SOURCING_FEE * book + C.COLLECTION_FEE * collected - dlg
                - C.REVIEW_COST_PER_ALERT * alerts - C.TECH_COST_PER_LOAN * loans) / max(loans, 1)

    galla_alerts = int((w.risk[w.risk.merchant_id.str.startswith("M")].groupby("merchant_id").band
                        .apply(lambda b: (b == "High").any())).sum())
    c_today = contribution(t.book, t.collected, t.loss_rate * t.book, 0, t.loans)
    c_galla = contribution(g.book, g.collected, g.loss_rate * g.book, galla_alerts, g.loans)
    mod, rule = m["model_or_rule"], m["rule_missed_instalment"]
    pct = lambda x: f"{x * 100:.1f}%"
    alerts_100 = sum(x["band"] != "Low" for x in q) / max(len(q), 1) * 100
    return {
        "kpis": [
            {"label": "Disbursement vs today's rule", "value": f"{(g.book / t.book - 1) * 100:+.0f}%",
             "hint": f"{inr(t.book / 1e7)} Cr → {inr(g.book / 1e7)} Cr".replace("₹", "₹")},
            {"label": "Loss rate (unpaid 30 d after maturity)", "value": f"{pct(t.loss_rate)} → {pct(g.loss_rate)}",
             "hint": "today's rule + fixed EDI → Galla limit + flex"},
            {"label": "Defaults flagged ≥14 days early", "value": pct(mod["flagged_ge14"]),
             "hint": f"model or missed instalment; rule alone {rule['flagged_ge14'] * 100:.0f}% ({mod['defaults']} held-out defaults)"},
            {"label": "Alerts per 100 loans / month", "value": f"{mod['alerts_per_100_per_month']:.1f}",
             "hint": f"sustained High; {alerts_100:.0f}% of active loans in queue today"},
            {"label": "Contribution per loan", "value": f"{inr(c_today)} → {inr(c_galla)}",
             "hint": "hypothetical fees and costs"}],
        "policyComparison": [
            {"metric": "Merchant stress days per loan", "fixed": round(pol.loc["stress_days", "galla_fixed"], 1),
             "flex": round(pol.loc["stress_days", "galla_flex"], 1), "unit": "days", "better": "lower"},
            {"metric": "Squeeze days per loan (cash short of running costs)",
             "fixed": round(pol.loc["squeeze_days", "galla_fixed"], 1),
             "flex": round(pol.loc["squeeze_days", "galla_flex"], 1), "unit": "days", "better": "lower"},
            {"metric": "Auto-debit bounces per loan", "fixed": round(pol.loc["bounces", "galla_fixed"], 1),
             "flex": round(pol.loc["bounces", "galla_flex"], 1), "unit": "", "better": "lower"},
            {"metric": "Unpaid 30 days after maturity", "fixed": round(pol.loc["loss_rate", "galla_fixed"] * 100, 2),
             "flex": round(pol.loc["loss_rate", "galla_flex"] * 100, 2), "unit": "% of book", "better": "lower"},
            {"metric": "Clean completions", "fixed": round(pol.loc["clean_completion", "galla_fixed"] * 100, 1),
             "flex": round(pol.loc["clean_completion", "galla_flex"] * 100, 1), "unit": "%", "better": "higher"},
            {"metric": "Lender NPV gap (cost of same-total)", "fixed": 0,
             "flex": round(pol.loc["npv_gap_pct", "galla_flex"] * 100, 2), "unit": "% of loan", "better": "lower"}],
        "underwriting": [
            {"metric": "Approval rate", "today": round(t.approval_rate * 100, 1), "galla": round(g.approval_rate * 100, 1),
             "unit": "%", "better": "higher"},
            {"metric": "₹ disbursed", "today": round(t.book / 1e7, 1), "galla": round(g.book / 1e7, 1),
             "unit": f"₹ Cr ({res[res.merchant_id.str.startswith('M')].merchant_id.nunique():,} merchants)",
             "better": "higher"},
            {"metric": "Loss rate", "today": round(t.loss_rate * 100, 2), "galla": round(g.loss_rate * 100, 2),
             "unit": "%", "better": "lower"},
            {"metric": "Clean completions", "today": round(t.clean_completion * 100, 1),
             "galla": round(g.clean_completion * 100, 1), "unit": "%", "better": "higher"}]
        + equal_loss_row(t),
        "byArchetype": [
            {"archetype": a.replace("_", " ").capitalize(),
             "fixedLossRate": round(float(arch.loc[a, ("loss_rate", "galla_fixed")]) * 100, 2)
             if pd.notna(arch.loc[a, ("loss_rate", "galla_fixed")]) else None,
             "flexLossRate": round(float(arch.loc[a, ("loss_rate", "galla_flex")]) * 100, 2)
             if pd.notna(arch.loc[a, ("loss_rate", "galla_flex")]) else None,
             "flaggedEarly": round(float(early.get(a, 0)) * 100)} for a in arch.index],
        "risk": [
            {"metric": "ROC-AUC (performing accounts)", "value": round(m["roc_auc_performing"], 3),
             "note": f"out-of-sample (cross-fit) and out-of-time; label: DPD ≥ 30 within {C.RISK_HORIZON} days"},
            {"metric": "PR-AUC", "value": round(m["pr_auc_performing"], 3),
             "note": f"base rate {m['base_rate_performing'] * 100:.1f}%"},
            {"metric": "Defaults flagged ≥14 days early — model or missed instalment", "value":
             round(m["model_or_rule"]["flagged_ge14"] * 100),
             "note": f"%; missed-instalment rule alone {round(rule['flagged_ge14'] * 100)}%"},
            {"metric": "Median lead time — model or missed instalment", "value": m["model_or_rule"]["median_lead_days"],
             "note": f"days; rule alone {rule['median_lead_days']}"},
            {"metric": "Income-driven defaults: median lead time, model", "value":
             m["income_driven"]["model"]["median_lead_days"],
             "note": f"days; rule alone {m['income_driven']['rule_missed_instalment']['median_lead_days']} "
                     f"(decline archetypes; strategic defaults give no income signal)"},
            {"metric": "High alerts per 100 loans per month", "value": round(mod["alerts_per_100_per_month"], 1),
             "note": f"rule alone {rule['alerts_per_100_per_month']:.1f}"}],
        "assumptions": {"sourcingFee": C.SOURCING_FEE, "collectionFee": C.COLLECTION_FEE, "dlgCap": C.DLG_CAP,
                        "reviewCostPerAlert": C.REVIEW_COST_PER_ALERT, "techCostPerLoan": C.TECH_COST_PER_LOAN},
        "holdbackDial": holdback_dial(t, g),
        "hazardSensitivity": hazard_rows(res),
        "extraTables": [t for ts in (json.loads((ROOT / "reports" / "studies.json").read_text()).values()
                                     if (ROOT / "reports" / "studies.json").exists() else []) for t in ts],
        "forecastMetrics": forecast_rows(),
        # Raw totals so the Assumptions panel can recompute contribution per loan live (same formula as above).
        "contributionInputs": {k: {"book": float(v.book), "collected": float(v.collected),
                                   "loss": float(v.loss_rate * v.book), "alerts": a, "loans": int(v.loans)}
                               for k, v, a in (("today", t, 0), ("galla", g, galla_alerts))},
        "synthetic": True,
    }


def hazard_rows(res):
    """Fixed vs flex at each behavioural-hazard multiplier: does flex still win if merchants behave worse?"""
    import backtest as B
    h = B.hazard_table(res)
    key = {"loss_rate": "loss", "squeeze_days": "squeeze", "bounces": "bounces"}
    return [{"hazard": float(k), **{f"{key[m]}{arm.split('_')[1].capitalize()}":
                                    round(float(h.loc[k, (m, arm)]) * (100 if m == "loss_rate" else 1), 2)
                                    for m in key for arm in ("galla_fixed", "galla_flex")}} for k in h.index]


def forecast_rows():
    """Accuracy of each forecaster on pre-loan rolling origins (forecast.metrics)."""
    p = ROOT / "reports" / "forecast_metrics.csv"
    if not p.exists():
        return []
    f = pd.read_csv(p)
    f = f[f.archetype == "all"]
    names = {"timesfm": "TimesFM 2.5 (zero-shot)", "baseline": "28-day avg × weekday",
             "ma90": "90-day average", "seasonal_naive": "Same day last year"}
    nz = lambda v: None if pd.isna(v) else round(float(v) * 100, 1)
    return [{"model": names.get(r.model, r.model), "wape": nz(r.wape_p50),
             "coverage": nz(r.coverage_p10_p90), "aboveP40": nz(r.exceed_p40)} for r in f.itertuples()]


def equal_loss_row(t):
    """₹ disbursed by Galla at today's loss rate, read off the holdback sweep (backtest.holdback_sweep)."""
    p = ROOT / "reports" / "holdback_sweep.csv"
    if not p.exists():
        return []
    sw = pd.read_csv(p).sort_values("loss_rate")
    book = float(np.interp(t.loss_rate, sw.loss_rate, sw.book))
    hb = float(np.interp(t.loss_rate, sw.loss_rate, sw.holdback))
    return [{"metric": f"₹ disbursed at today's loss rate (holdback {hb * 100:.0f}%)",
             "today": round(t.book / 1e7, 1), "galla": round(book / 1e7, 1), "unit": "₹ Cr", "better": "higher"}]


def holdback_dial(t, g):
    """The lender's risk dial: Galla book vs loss rate across holdbacks, today's rule as one point,
    and the economics of the extra lending at the chosen holdback."""
    p = ROOT / "reports" / "holdback_sweep.csv"
    if not p.exists():
        return None
    sw = pd.read_csv(p).sort_values("holdback")
    interest = loan.contract(100_000)["total"] / 100_000 - 1          # gross interest over the tenure
    extra_book, extra_loss = g.book - t.book, g.loss_rate * g.book - t.loss_rate * t.book
    return {
        "points": [{"holdback": round(r.holdback, 3), "bookCr": round(r.book / 1e7, 2),
                    "lossRate": round(r.loss_rate * 100, 2)} for r in sw.itertuples()],
        "today": {"bookCr": round(t.book / 1e7, 2), "lossRate": round(t.loss_rate * 100, 2)},
        "chosenHoldback": C.HOLDBACK,
        "equalLossHoldback": round(float(np.interp(t.loss_rate, sw.sort_values("loss_rate").loss_rate,
                                                   sw.sort_values("loss_rate").holdback)), 3),
        "extraBookCr": round(extra_book / 1e7, 2), "extraLossCr": round(extra_loss / 1e7, 2),
        "marginalLossRate": round(extra_loss / extra_book * 100, 1) if extra_book > 0 else None,
        "grossInterestRate": round(interest * 100, 1),
    }


def main(source="timesfm"):
    w = World(source)
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.json"):           # bundles for merchants no longer in the queue must not linger
        old.unlink()
    write = lambda n, x: (OUT / f"{n}.json").write_text(json.dumps(x, default=lambda v: v.item()))
    for sc, label in SCENARIOS.items():
        shock = None if sc == "base" else G.SHOCK_DAYS.get(sc, G.SHOCK_DAY)
        write(f"ramesh_{sc}", bundle(w, f"R_{sc}", sc, label, shock, C.DEMO_MERCHANT))
    q = queue(w)
    write("merchants", q)
    for x in [x for x in q if x["band"] != "Low"]:   # every queue row must open its own merchant page
        write(f"merchant_{x['id']}", bundle(w, x["id"]))
    write("applications", applications(w))
    write("portfolio", portfolio(w, q))
    print(f"wrote {len(list(OUT.glob('*.json')))} files to {OUT}; queue: "
          f"{sum(x['band'] == 'High' for x in q)} High, {sum(x['band'] == 'Medium' for x in q)} Medium of {len(q)}")


if __name__ == "__main__":
    import sys
    main(sys.argv[1] if len(sys.argv) > 1 else "timesfm")
