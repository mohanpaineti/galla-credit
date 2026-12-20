"""P1/P2 evidence studies → reports/studies.json; export.py shows each as a table on the Business impact page.

  .venv/bin/python studies.py [all|limits|aa|arms|seeds|risk|forecast ...]

Each study returns {"title", "note", "columns", "rows"}. Re-running one study keeps the others in the file.
"""
import json
import sys
import zlib
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

import backtest as B
import config as C
import forecast as F
import loan
import risk as R
from export import inr

ROOT = Path(__file__).parent
OUT = ROOT / "reports" / "studies.json"
pct = lambda x, d=2: None if pd.isna(x) else round(float(x) * 100, d)
cr = lambda x: round(float(x) / 1e7, 2)


def _world(source="timesfm"):
    m, obs, hid = B.load_world()
    return (m[m.merchant_id.str.startswith("M")], obs.groupby("merchant_id"), hid.groupby("merchant_id"),
            F.index(F.load(source)))


def _pass(w, **kw):
    """One portfolio backtest pass at hazard 1 with run_merchant options (policies, aa_income, salt)."""
    m, og, hg, fx = w
    rows = []
    for s in m.itertuples():
        _, r, _ = B.run_merchant(s, og.get_group(s.merchant_id), hg.get_group(s.merchant_id), fx,
                                 hazards=(1.0,), keep_ledgers=False, **kw)
        rows += r
    return pd.DataFrame(rows).merge(m[["merchant_id", "h_archetype"]], on="merchant_id")


# --------------------------------------------------------------------------- limits
def limits(w):
    """Ramesh's limit vs holdback × forecast quantile (P30 is interpolated between stored P10 and P40)."""
    m, obs, _ = B.load_world()
    fx = w[3]
    s = m.set_index("merchant_id").loc["R_base"]
    qr = obs[obs.merchant_id == "R_base"].qr_inflow.to_numpy()
    d0 = int(s.origin_day)
    mean90 = float(qr[d0 - 90:d0].mean())
    f = fx[("R_base", 0)]                                  # columns p10, p40, p50, p60, p90
    levels = {"P30 (more cautious)": f[:, 0].mean() + (f[:, 1].mean() - f[:, 0].mean()) * 2 / 3,
              "P40 (chosen)": f[:, 1].mean(), "P50 (median)": f[:, 2].mean()}
    hbs, base, rows = (0.15, 0.20, 0.25), C.HOLDBACK, []
    try:
        for name, lvl in levels.items():
            row = [name, round(lvl)]
            for hb in hbs:
                C.HOLDBACK = hb
                r = loan.limit(lvl, mean90)
                row.append(f"{inr(r['limit'])} ({r['binding'].split(' (')[0]})")
            rows.append(row)
    finally:
        C.HOLDBACK = base
    return {"title": "Limit sensitivity — Ramesh (requested ₹2,00,000)",
            "note": "Galla limit by forecast quantile and holdback; brackets = binding constraint. "
                    "Today's rule gives ₹1,25,000 regardless.",
            "columns": ["Forecast level", "₹/day", *[f"Holdback {int(h * 100)}%" for h in hbs]], "rows": rows}


# --------------------------------------------------------------------------- AA affordability
def aa(w):
    rows = []
    for name, flag in (("Store-type prior (today's design)", False), ("Bank statements via AA", True)):
        r = _pass(w, policies=("flex",), aa_income=flag)
        g = B._agg(r[(r.arm == "galla_flex")])
        rows.append([name, int(g.loans), cr(g.book), pct(g.loss_rate), pct(g.default_rate, 1)])
    return {"title": "Affordability on AA bank income vs a store-type prior",
            "note": "If every applicant shared bank statements at application, the 12% margin check uses actual "
                    "total income instead of Paytm income ÷ assumed digital share. Galla limit + flex, hazard 1×.",
            "columns": ["Total-income source", "Loans", "₹ Cr", "Loss %", "Default %"], "rows": rows}


# --------------------------------------------------------------------------- repayment arms
ARMS = {"fixed": "Fixed daily EDI", "flex": "Galla flex (daily)", "pct_settlement": "% of settlement (MCA-style)",
        "seasonal_monthly": "Seasonal monthly (flex, AutoPay)", "monthly_emi": "Fixed monthly EMI (AutoPay)"}


def arms(w):
    r = _pass(w, policies=tuple(ARMS))
    rows = []
    for p, name in ARMS.items():
        a = r[r.arm == f"galla_{p}"]
        g, sg = B._agg(a), B._agg(a[a.h_archetype == "seasonal"])
        rows.append([name, pct(g.loss_rate), pct(g.default_rate, 1), round(g.squeeze_days, 1),
                     round(g.bounces, 1), pct(g.clean_completion, 1), round(sg.squeeze_days, 1)])
    return {"title": "Repayment options compared (same Galla limit, hazard 1×)",
            "note": "Monthly arms: no settlement sweep; the merchant saves the daily share and AutoPay collects "
                    "every 30 days. Same total for all arms except % of settlement, which has no fixed schedule.",
            "columns": ["Option", "Loss %", "Default %", "Squeeze days", "Bounces", "Clean %",
                        "Squeeze days (seasonal)"], "rows": rows}


# --------------------------------------------------------------------------- seeds
def seeds(w, n=5):
    rows, diffs = [], []
    for k in range(n):
        r = _pass(w, salt="" if k == 0 else f"#{k}")
        f, x = B._agg(r[r.arm == "galla_fixed"]), B._agg(r[r.arm == "galla_flex"])
        diffs.append(x.loss_rate - f.loss_rate)
        rows.append([f"Seed {k}" + (" (reported)" if k == 0 else ""), pct(f.loss_rate), pct(x.loss_rate),
                     pct(x.loss_rate - f.loss_rate), round(f.squeeze_days - x.squeeze_days, 1)])
    d = np.array(diffs)
    rows.append(["Mean ± sd", None, None, f"{d.mean() * 100:+.2f} ± {d.std(ddof=1) * 100:.2f}",
                 f"flex lower loss in {(d < 0).sum()}/{n}"])
    return {"title": "Behavioural randomness: 5 seeds",
            "note": "Same synthetic world and TimesFM forecasts; only the merchants' random dodge/closure draws "
                    "change. Re-sampling whole worlds needs a TimesFM re-run per world (~20 min each) — not done.",
            "columns": ["Seed", "Loss fixed %", "Loss flex %", "Flex − fixed (pp)", "Squeeze days saved"],
            "rows": rows}


# --------------------------------------------------------------------------- risk
def _crossfit(df, features):
    snap = R.snapshots(df[df.merchant_id.str.startswith("M")])
    keep = R.FEATURES
    R.FEATURES = features
    try:
        te = []
        for fold in (0, 1):
            tr, t = R.split(snap, fold)
            te.append(t.assign(raw=R.train(tr).predict(t[features])))
    finally:
        R.FEATURES = keep
    te = pd.concat(te)
    return R.finish(te, np.sort(te[te.performing].raw.to_numpy()))


def _risk_row(name, te):
    p = te[te.performing]
    both = R.lead_report(te, (te.band == "High") | (te.overdue_edi >= 1), te)
    return [name, round(roc_auc_score(p.y, p.raw), 3), round(average_precision_score(p.y, p.raw), 3),
            pct(both["flagged_ge14"], 0), both["median_lead_days"]]


def risk(w):
    tfm = R.build("timesfm")
    base = R.build("baseline")            # same ledgers; only the forecast-derived features change
    no_fc = [f for f in R.FEATURES if f not in R.FAMILIES["forecast_gap"]]
    te = _crossfit(tfm, R.FEATURES)
    ablation = {"title": "Does TimesFM help the early warning? (feature ablation)",
                "note": "Cross-fit, out-of-time, performing snapshots. Same loans and labels; only the forecast "
                        "features change. Lead = model or missed instalment.",
                "columns": ["Features", "ROC-AUC", "PR-AUC", "Flagged ≥14 d %", "Median lead (d)"],
                "rows": [_risk_row("TimesFM forecast features", te),
                         _risk_row("Baseline (28-day × weekday) forecast features", _crossfit(base, R.FEATURES)),
                         _risk_row("No forecast features", _crossfit(tfm, no_fc))]}

    p = te[te.performing]
    calib = []
    for b in ("Low", "Medium", "High"):
        x = p[p.band == b]
        calib.append([b, pct(len(x) / len(p), 1), pct(x.y.mean())])
    for q, x in p.groupby(pd.qcut(p.score.rank(method="first"), 5, labels=False)):
        calib.append([f"Score quintile {q + 1} ({x.score.min():.0f}–{x.score.max():.0f})",
                      pct(len(x) / len(p), 1), pct(x.y.mean())])
    calibration = {"title": "Score calibration: observed default rate by band",
                   "note": f"Share of performing snapshots and share that hit DPD ≥ 30 within {C.RISK_HORIZON} "
                           "days. The score ranks risk; it is not a PD — a lender would calibrate on real outcomes.",
                   "columns": ["Group", "Snapshots %", "Defaulted within 90 d %"], "rows": calib}

    m = B.load_world()[0].set_index("merchant_id")
    fair = []
    for col in ("city", "store_type"):
        for g, x in p.groupby(p.merchant_id.map(m[col])):
            lead = R.lead_report(te[te.merchant_id.isin(x.merchant_id.unique())],
                                 te[te.merchant_id.isin(x.merchant_id.unique())].band == "High",
                                 te[te.merchant_id.isin(x.merchant_id.unique())])
            auc = round(roc_auc_score(x.y, x.raw), 3) if x.y.nunique() == 2 and x.y.sum() >= 5 else None
            fair.append([f"{col.replace('_', ' ')}: {g}", x.merchant_id.nunique(), pct(x.y.mean()),
                         pct((x.band == "High").mean()), auc, pct(lead["flagged_ge14"], 0)])
    fairness = {"title": "Fairness check by city and store type",
                "note": "Performing snapshots, cross-fit. Alert rate should track the default rate; AUC shown when "
                        "a group has ≥ 5 defaults. City/store type are never model features.",
                "columns": ["Group", "Loans", "Default rate %", "High alert %", "ROC-AUC", "Flagged ≥14 d %"],
                "rows": fair}
    return [ablation, calibration, fairness]


# --------------------------------------------------------------------------- forecast post-processing
def forecast(w):
    """Festival adjustment layer + conformal P40 shift on stored TimesFM forecasts (pre-loan origins).
    Two merchant folds: fit on one, evaluate on the other, then swap."""
    obs = pd.read_parquet(ROOT / "data" / "daily.parquet", columns=["merchant_id", "day", "qr_inflow", "festival"])
    y = F.series(obs)
    fest = {mid: g["festival"].to_numpy(np.float32) for mid, g in obs.groupby("merchant_id", sort=False)}
    fc = F.load("timesfm")
    fc = fc[(fc.loan_day < 0) & fc.merchant_id.str.startswith("M")].copy()
    tgt = (fc.origin + fc.h - 1).to_numpy()
    mids = fc.merchant_id.to_numpy()
    fc["y"] = [y[m][d] for m, d in zip(mids, tgt)]
    fc["fest"] = [fest[m][d] for m, d in zip(mids, tgt)]
    fc["fold"] = [zlib.crc32(m.encode()) % 2 for m in mids]
    fc["fbin"] = pd.cut(fc.fest, [-1, 0, 0.1, 0.3, 10], labels=False)

    def score(d, mult=1.0, c=1.0):
        q = {k: d[k] * mult for k in F.Q}
        fd = d.fest > 0
        return [pct(np.abs(d.y - q["p50"]).sum() / d.y.sum(), 1),
                pct(np.abs(d.y[fd] - q["p50"][fd]).sum() / d.y[fd].sum(), 1),
                pct(((d.y >= q["p10"]) & (d.y <= q["p90"])).mean(), 1), pct((d.y >= c * q["p40"]).mean(), 1)]

    res = {"raw": [], "fest": [], "conf": [], "both": []}
    for k in (0, 1):
        fit, ev = fc[fc.fold == k], fc[fc.fold != k]
        r = (fit.y / fit.p50).groupby(fit.fbin).median()
        r = r / r.loc[0]                                   # uplift vs non-festival days
        mult = ev.fbin.map(r).fillna(1.0).to_numpy()
        c = float(np.quantile(fit.y / fit.p40, 1 - 0.60))  # P(y >= c·P40) = 60% on the fit fold
        cf = float(np.quantile(fit.y / (fit.p40 * fit.fbin.map(r).fillna(1.0)), 0.40))
        res["raw"].append(score(ev))
        res["fest"].append(score(ev, mult))
        res["conf"].append(score(ev, 1.0, c))
        res["both"].append(score(ev, mult, cf))
    avg = lambda v: [round(float(np.mean([x[i] for x in v])), 1) for i in range(4)]
    names = {"raw": "TimesFM as is", "fest": "+ festival adjustment layer", "conf": "+ conformal P40 shift",
             "both": "+ both"}
    return {"title": "Forecast post-processing: festival layer and conformal P40",
            "note": "Pre-loan rolling origins; fit on one half of merchants, evaluated on the other (swapped, "
                    "averaged). Targets: P10–P90 coverage 80%, actual ≥ P40 60%. The synthetic world has a built-in "
                    "festival uplift, so the layer's gain here is an upper bound; real uplift must be fit on real data.",
            "columns": ["Variant", "WAPE %", "WAPE festival days %", "P10–P90 coverage %", "Actual ≥ P40 %"],
            "rows": [[names[k], *avg(v)] for k, v in res.items()]}


STUDIES = {"limits": limits, "aa": aa, "arms": arms, "seeds": seeds, "risk": risk, "forecast": forecast}


def main(names):
    w = _world()
    out = json.loads(OUT.read_text()) if OUT.exists() else {}
    for n in names:
        r = STUDIES[n](w)
        out[n] = r if isinstance(r, list) else [r]
        OUT.write_text(json.dumps(out, indent=1, default=float))
        for t in out[n]:
            print(f"\n== {t['title']}\n" + pd.DataFrame(t["rows"], columns=t["columns"]).to_string(index=False))


if __name__ == "__main__":
    args = sys.argv[1:] or ["all"]
    main(list(STUDIES) if args == ["all"] else args)
