"""Early-warning risk model (§6): daily features on the Galla flex book, LightGBM on weekly snapshots,
0–100 score against a frozen reference, family-level reasons, and the signal-type rule layer.

  .venv/bin/python risk.py   → models/risk.txt, models/risk_reference.npy,
                               data/risk_daily.parquet, reports/risk_metrics.json
"""
import json
import zlib
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

import config as C
import forecast as F
import loan

ROOT = Path(__file__).parent
DATA, MODELS, REPORTS = ROOT / "data", ROOT / "models", ROOT / "reports"
ARM = "galla_flex"

FAMILIES = {
    "forecast_gap": ["gap7", "gap14", "below_p10_14", "p40_trend", "fc_width", "wape14"],
    "income_drift": ["r7_28", "r7_90", "r28_pre"],
    "qr_behaviour": ["txn_r", "payers_r", "ticket_r", "zero_days14"],
    "repayment": ["dpd", "overdue_edi", "bounces14", "bounces30", "autopay_share30", "lag_k"],
    "profile": ["bureau_score", "bureau_obligations", "active_daily_loans", "inquiries_30d", "loan_to_capacity"],
    "aa": ["has_aa", "aa_r", "paytm_share_obs"],
}
FEATURES = [f for fs in FAMILIES.values() for f in fs]
MONOTONE = {"dpd": 1, "overdue_edi": 1, "bounces14": 1, "bounces30": 1, "bureau_score": -1}
NEVER = {"true_income", "other_income", "opex", "paytm_share", "aa_credits_raw", "h_archetype"}
assert not NEVER & set(FEATURES)


# --------------------------------------------------------------------------- features
def _roll(a, w, how="mean"):
    r = pd.Series(a, dtype="float64").rolling(w, min_periods=1)
    return (r.mean() if how == "mean" else r.sum()).to_numpy()


def features(s, o, h, led, fx, principal):
    """Daily features for loan days 0..364 using only data the lender has at the end of each day."""
    mid, d0, n = s.merchant_id, s.origin_day, C.TENURE_DAYS
    q_orig = o["qr_inflow"].to_numpy(np.float64)
    q = q_orig.copy()
    led = led.sort_values("t")
    q[d0:d0 + len(led)] = led["qr"].to_numpy()          # what the lender saw (after any dodge)
    moved = np.where(q_orig > 0, q / np.maximum(q_orig, 1e-9), 1.0)
    txn, payers = o["txn_count"].to_numpy() * moved, o["unique_payers"].to_numpy() * moved
    ticket = o["avg_ticket"].to_numpy(np.float64)
    pre = slice(d0 - 90, d0)
    t = np.arange(n)
    d = d0 + t
    k = t - t % 7
    fc = np.stack([fx[(mid, kk)][tt - kk] for tt, kk in zip(t, k)])
    p10, p40, p50, p90 = fc[:, 0], fc[:, 1], fc[:, 2], fc[:, 4]
    lvl = {kk: fx[(mid, kk)][:, 1].mean() for kk in np.unique(k)}
    width = {kk: np.mean((fx[(mid, kk)][:, 4] - fx[(mid, kk)][:, 0]) / np.maximum(fx[(mid, kk)][:, 2], 1))
             for kk in np.unique(k)}
    qt = q[d]
    m7, m28, m90 = (_roll(q, w)[d] for w in (7, 28, 90))
    c = loan.contract(principal)
    lg = led.set_index("t").reindex(t)
    f = pd.DataFrame({
        "merchant_id": mid, "t": t, "day": d,
        "gap7": _roll(qt, 7, "sum") / np.maximum(_roll(p40, 7, "sum"), 1),
        "gap14": _roll(qt, 14, "sum") / np.maximum(_roll(p40, 14, "sum"), 1),
        "below_p10_14": _roll((qt < p10).astype(float), 14, "sum"),
        "p40_trend": np.array([lvl[kk] for kk in k]) / max(lvl[0], 1),
        "fc_width": np.array([width[kk] for kk in k]),
        "wape14": _roll(np.abs(qt - p50), 14, "sum") / np.maximum(_roll(p50, 14, "sum"), 1),
        "r7_28": m7 / np.maximum(m28, 1), "r7_90": m7 / np.maximum(m90, 1),
        "r28_pre": m28 / max(q[pre].mean(), 1),
        "txn_r": _roll(txn, 7)[d] / max(txn[pre].mean(), 1),
        "payers_r": _roll(payers, 28)[d] / max(payers[pre].mean(), 1),
        "ticket_r": _roll(ticket, 28)[d] / max(ticket[pre].mean(), 1),
        "zero_days14": _roll((q < 1).astype(float), 14, "sum")[d],
        "dpd": lg["dpd"].to_numpy(), "overdue_edi": lg["overdue"].to_numpy() / c["edi"],
        "bounces14": _roll(lg["bounce"].astype(float).to_numpy(), 14, "sum"),
        "bounces30": _roll(lg["bounce"].astype(float).to_numpy(), 30, "sum"),
        "autopay_share30": _roll(lg["autopay"].to_numpy(), 30, "sum")
                           / np.maximum(_roll(lg["collected"].to_numpy(), 30, "sum"), 1),
        "lag_k": lg["lag"].to_numpy() / c["k_rupees"],
        "bureau_score": s.bureau_score, "bureau_obligations": s.bureau_obligations,
        "active_daily_loans": s.active_daily_loans, "inquiries_30d": s.inquiries_30d,
        "loan_to_capacity": c["edi"] / max(C.HOLDBACK * lvl[0], 1),
    })
    aa = h["aa_credits_raw"].to_numpy(np.float64)
    has = (s.aa_consent_day >= 0) & (d >= s.aa_consent_day)
    aa28 = _roll(aa, 28)[d]
    # Same 28 days last year: if this year's level matches it, the dip happened last year too (seasonal).
    m28_all = _roll(q, 28)
    f["yoy"] = np.where(d - 364 >= 27, m28 / np.maximum(m28_all[np.maximum(d - 364, 0)], 1), np.nan)
    f["has_aa"] = has.astype(float)
    # AA returns past statements: compare with the same 28 days last year (seasonal-aware), else pre-loan.
    aa28_all = _roll(aa, 28)
    aa_ref = np.where(d - 364 >= 27, aa28_all[np.maximum(d - 364, 0)], aa[pre].mean())
    f["aa_r"] = np.where(has, aa28 / np.maximum(aa_ref, 1), np.nan)
    f["paytm_share_obs"] = np.where(has, m28 / np.maximum(aa28, 1), np.nan)
    return f


def build(source="timesfm", ids=None):
    m = pd.read_parquet(DATA / "merchants.parquet").set_index("merchant_id", drop=False)
    bt = pd.read_parquet(DATA / "backtest.parquet")
    bt = bt[(bt.arm == ARM) & (bt.hazard == 1.0) & bt.booked].set_index("merchant_id")
    led = pd.read_parquet(DATA / "ledgers.parquet", filters=[("arm", "==", ARM)])
    obs = pd.read_parquet(DATA / "daily.parquet")
    hid = pd.read_parquet(DATA / "hidden.parquet", columns=["merchant_id", "day", "aa_credits_raw"])
    fx = F.index(F.load(source))
    og, hg, lgg = obs.groupby("merchant_id"), hid.groupby("merchant_id"), led.groupby("merchant_id")
    out = []
    for mid in bt.index if ids is None else [i for i in ids if i in bt.index]:
        f = features(m.loc[mid], og.get_group(mid), hg.get_group(mid), lgg.get_group(mid), fx,
                     bt.loc[mid, "principal"])
        dt = bt.loc[mid, "first_dpd30"]
        f["default_t"] = dt if pd.notna(dt) else np.nan
        out.append(f)
    df = pd.concat(out, ignore_index=True)
    df["y"] = ((df.default_t > df.t) & (df.default_t <= df.t + C.RISK_HORIZON)).astype(int)
    df["performing"] = (df.dpd == 0) & (df.overdue_edi < 2)
    df["archetype"] = df.merchant_id.map(m["h_archetype"])    # evaluation only, never a feature
    return df


# --------------------------------------------------------------------------- model
def snapshots(df):
    """Weekly, before default, with a full label window."""
    s = df[(df.t % 7 == 6) & (df.t + C.RISK_HORIZON < C.TENURE_DAYS + 30)]
    return s[~(s.default_t <= s.t)]


def fold_of(mid):
    return zlib.crc32(mid.encode()) % 2


def split(s, fold):
    """Train on one half of merchants before the cutoff; test on the other half after cutoff + purge."""
    g = s.merchant_id.map(fold_of) == fold
    return s[g & (s.day < C.OOT_CUTOFF_DAY)], s[~g & (s.day >= C.OOT_CUTOFF_DAY + C.OOT_PURGE)]


def train(tr):
    pos = tr.y.sum()
    params = dict(objective="binary", learning_rate=0.05, num_leaves=15, min_child_samples=50,
                  feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1, verbose=-1, seed=C.SEED,
                  scale_pos_weight=(len(tr) - pos) / max(pos, 1),
                  monotone_constraints=[MONOTONE.get(f, 0) for f in FEATURES])
    return lgb.train(params, lgb.Dataset(tr[FEATURES], tr.y), num_boost_round=300)


def to_score(raw, ref):
    """Percentile vs frozen reference, mapped so the configured alert rates land on bands 40 / 70."""
    pct = np.searchsorted(ref, raw, side="right") / len(ref)
    pm, ph = 1 - C.ALERT_RATE_MEDIUM, 1 - C.ALERT_RATE_HIGH
    return np.interp(pct, [0, pm, ph, 1], [0, C.BAND_MEDIUM, C.BAND_HIGH, 100])


def band(score):
    return np.where(score >= C.BAND_HIGH, "High", np.where(score >= C.BAND_MEDIUM, "Medium", "Low"))


# --------------------------------------------------------------------------- signal type + reasons
def signal_type(f):
    """§6.7 rules on observable features. Vectorised over rows."""
    dropped = (f.r28_pre <= 1 - C.SIGNAL_DROP) | (f.r7_28 * f.r28_pre <= 1 - C.SIGNAL_DROP)  # 28d or 7d level
    unexpected = ~(f.yoy >= C.SIGNAL_YOY_MIN)                       # no last-year data → unexpected
    steady_ticket = (f.ticket_r - 1).abs() <= C.SIGNAL_TICKET_STEADY
    paying = (f.dpd == 0) & (f.overdue_edi < 1)
    aa_stable = (f.has_aa == 1) & (f.aa_r >= 1 - C.SIGNAL_AA_STABLE)     # flat or rising total income
    aa_falling = (f.has_aa == 1) & (f.aa_r < 1 - C.SIGNAL_AA_STABLE)
    sig = np.select(
        [~dropped, aa_stable, aa_falling, ~unexpected & paying, unexpected & steady_ticket & paying],
        ["none", "resolved_aa", "decline", "seasonal", "channel_shift"], default="decline")
    return pd.Series(sig, index=f.index)


def _pct(x):
    return f"{abs(1 - x) * 100:.0f}%"


def phrase(fam, r):
    if fam == "forecast_gap":
        return (f"Paytm income {_pct(r.gap14)} below the conservative forecast; "
                f"{r.below_p10_14:.0f} of last 14 days under the expected range" if r.gap14 < 1
                else "Paytm income in line with forecast")
    if fam == "income_drift":
        return f"Paytm QR income {'down' if r.r28_pre < 1 else 'up'} {_pct(r.r28_pre)} vs pre-loan 90-day average"
    if fam == "qr_behaviour":
        if abs(r.ticket_r - 1) <= C.SIGNAL_TICKET_STEADY and r.payers_r < 0.85:
            return ("Fewer customers paying via Paytm, bill size steady — pattern consistent with a switch "
                    "to another QR (not confirmed)")
        if r.ticket_r < 1 - C.SIGNAL_TICKET_STEADY:
            return f"Smaller bills ({_pct(r.ticket_r)} down) and fewer customers ({_pct(r.payers_r)} down)"
        return f"{r.zero_days14:.0f} days without Paytm payments in the last 14"
    if fam == "repayment":
        if r.overdue_edi >= 0.5:
            return (f"Shortfall equal to {r.overdue_edi:.0f} days of instalments; "
                    f"{r.bounces14:.0f} auto-debit bounces in 14 days")
        if r.bounces30 > 0:
            return f"{r.bounces30:.0f} auto-debit bounces in 30 days"
        return f"Repayment {r.lag_k * 100:.0f}% of the way to the deferral limit"
    if fam == "profile":
        parts = []
        if r.loan_to_capacity >= 0.9:
            parts.append(f"Loan uses {r.loan_to_capacity * 100:.0f}% of repayment capacity")
        if r.active_daily_loans > 0:
            parts.append(f"{r.active_daily_loans:.0f} other daily loans")
        if r.bureau_score < 680:
            parts.append(f"credit score {r.bureau_score:.0f}")
        return "; ".join(parts) or "Profile"
    if fam == "aa":
        return f"Bank credits (with consent) at {r.aa_r * 100:.0f}% of the same period last year"
    return fam


def notable(fam, r):
    """Show a family as a reason only when its data says something a reviewer can act on."""
    return {
        "forecast_gap": r.gap14 < 0.95,
        "income_drift": r.r28_pre < 0.95,
        "qr_behaviour": r.payers_r < 0.85 or r.ticket_r < 1 - C.SIGNAL_TICKET_STEADY or r.zero_days14 >= 2,
        "repayment": r.overdue_edi >= 0.5 or r.bounces30 > 0 or r.lag_k >= 0.25,
        "profile": r.loan_to_capacity >= 0.9 or r.active_daily_loans > 0 or r.bureau_score < 680,
        "aa": r.has_aa == 1,
    }[fam]


def explain(booster, f, top=3):
    """Top-3 reason strings per row from LightGBM's native SHAP values summed by feature family."""
    contrib = booster.predict(f[FEATURES], pred_contrib=True)[:, :-1]
    fam = pd.DataFrame({k: contrib[:, [FEATURES.index(x) for x in v]].sum(1) for k, v in FAMILIES.items()})
    out = []
    for i, r in enumerate(f.itertuples()):
        ranked = fam.iloc[i].sort_values(ascending=False)
        out.append([phrase(k, r) for k, v in ranked.items() if v > 0 and notable(k, r)][:top]
                   or ["Small shifts in several signals; no single cause"])
    return out


def score(df, booster, ref):
    df = df.copy()
    df["raw"] = booster.predict(df[FEATURES])
    return finish(df, ref)


def finish(df, ref):
    """raw model output → 0–100 score, signal type, policy caps, band."""
    df["score"] = np.floor(to_score(df.raw.to_numpy(), ref))   # whole numbers (down), so the shown score matches its band
    df["signal"] = signal_type(df)
    # Sticky decline: once a fall is confirmed as a decline (smaller bills), a later steady-bill reading doesn't
    # relabel it a channel shift while income is still down; only AA data or a recovery clears it.
    order = df.sort_values(["merchant_id", "t"]).index
    seen = df.loc[order, "signal"].eq("decline").groupby(df.loc[order, "merchant_id"]).cummax()
    down = (df.r28_pre <= 1 - C.SIGNAL_DROP) | (df.r7_28 * df.r28_pre <= 1 - C.SIGNAL_DROP)
    df.loc[seen[seen].index.intersection(df.index[(df.signal == "channel_shift") & down]), "signal"] = "decline"
    # Policy layer (§6.7): an unverified channel shift with repayments on time is a Medium (request AA),
    # never High; total income confirmed stable by AA goes back to Low.
    df.loc[df.signal == "channel_shift", "score"] = df.loc[df.signal == "channel_shift", "score"].clip(
        upper=C.BAND_HIGH - 1)
    for sig in ("resolved_aa", "seasonal"):      # expected seasonal dip with repayments on time: no alert
        df.loc[df.signal == sig, "score"] = df.loc[df.signal == sig, "score"].clip(upper=C.BAND_MEDIUM - 1)
    df["band"] = band(df.score.to_numpy())
    return df


# --------------------------------------------------------------------------- evaluation
def sustained_alerts(snap, flag):
    """First snapshot per loan where `flag` holds for 2 consecutive weekly snapshots."""
    s = snap.assign(flag=flag).sort_values(["merchant_id", "t"])
    two = s.flag & s.groupby("merchant_id").flag.shift(1, fill_value=False)
    return s[two].groupby("merchant_id").t.min()


def lead_report(snap, flag, all_snap):
    alert_t = sustained_alerts(snap, flag)
    loans = all_snap.groupby("merchant_id").agg(default_t=("default_t", "first"), months=("t", "size"))
    loans["months"] = loans.months * 7 / 30
    loans["alert_t"] = alert_t
    d = loans[loans.default_t.notna()]
    lead = (d.default_t - d.alert_t).where((d.alert_t < d.default_t) & (d.default_t - d.alert_t <= 90))
    return {"defaults": int(len(d)), "flagged_ge14": float((lead >= 14).mean()) if len(d) else None,
            "median_lead_days": float(lead.median()) if lead.notna().any() else None,
            "alerts_per_100_per_month": float(loans.alert_t.notna().sum() / loans.months.sum() * 100)}


def evaluate(booster, ref, train_s, test_s):
    perf = test_s[test_s.performing]
    m = {"train_snapshots": int(len(train_s)), "test_snapshots": int(len(test_s)),
         "base_rate_performing": float(perf.y.mean()),
         "roc_auc_performing": float(roc_auc_score(perf.y, perf.raw)),
         "pr_auc_performing": float(average_precision_score(perf.y, perf.raw)),
         "roc_auc_all": float(roc_auc_score(test_s.y, test_s.raw))}
    # Lead time on test loans: model at its High band; rule "one missed instalment" (today's practice);
    # model again at the rule's alert volume (score threshold tuned to match).
    model = lead_report(test_s, test_s.band == "High", test_s)
    rule = lead_report(test_s, test_s.overdue_edi >= 1, test_s)
    best = None
    for x in range(40, 100):
        r = lead_report(test_s, test_s.score >= x, test_s)
        if best is None or abs(r["alerts_per_100_per_month"] - rule["alerts_per_100_per_month"]) < abs(
                best[1]["alerts_per_100_per_month"] - rule["alerts_per_100_per_month"]):
            best = (x, r)
    both = lead_report(test_s, (test_s.band == "High") | (test_s.overdue_edi >= 1), test_s)
    m.update({"model": model, "rule_missed_instalment": rule,
              "model_at_rule_volume": {"score_threshold": best[0], **best[1]},
              "model_or_rule": both})
    # Income-driven defaults (hidden archetype used for evaluation only): where an early warning can exist.
    inc = test_s[test_s.archetype.isin(["decline", "decline_shift"])]
    m["income_driven"] = {"model": lead_report(inc, inc.band == "High", inc),
                          "rule_missed_instalment": lead_report(inc, inc.overdue_edi >= 1, inc)}
    a = sustained_alerts(test_s, test_s.band == "High")
    d = test_s.groupby("merchant_id").agg(default_t=("default_t", "first"), archetype=("archetype", "first"))
    d = d[d.default_t.notna()].assign(lead=lambda x: x.default_t - a.reindex(x.index))
    m["flagged_ge14_by_archetype"] = (d.lead >= 14).groupby(d.archetype).mean().round(3).to_dict()
    perf = test_s[(test_s.r28_pre <= 1 - C.SIGNAL_DROP)]
    m["signal_vs_archetype"] = pd.crosstab(perf.archetype, perf.signal).to_dict()
    return m


def main(source="timesfm"):
    df = build(source)
    snap = snapshots(df[df.merchant_id.str.startswith("M")])
    tests, n_train = [], 0
    for fold in (0, 1):                          # cross-fit: every merchant is scored out-of-sample once
        tr, te = split(snap, fold)
        b = train(tr)
        te = te.assign(raw=b.predict(te[FEATURES]))
        tests.append(te)
        n_train += len(tr)
    te = pd.concat(tests)
    te = finish(te, np.sort(te[te.performing].raw.to_numpy()))
    # Final model: all merchants, snapshots before the cutoff. Reference = its out-of-time performing scores.
    pre = snap[snap.day < C.OOT_CUTOFF_DAY]
    booster = train(pre)
    post = snap[(snap.day >= C.OOT_CUTOFF_DAY + C.OOT_PURGE) & snap.performing]
    ref = np.sort(booster.predict(post[FEATURES]))
    MODELS.mkdir(exist_ok=True)
    booster.save_model(str(MODELS / "risk.txt"))
    np.save(MODELS / "risk_reference.npy", ref)
    metrics = evaluate(booster, ref, pre, te)
    metrics["train_snapshots_per_fold"] = n_train // 2
    metrics["source"] = source
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "risk_metrics.json").write_text(json.dumps(metrics, indent=2, default=str))
    scored = score(df, booster, ref)
    scored.drop(columns=["raw"]).to_parquet(DATA / "risk_daily.parquet")
    return metrics, scored, booster


if __name__ == "__main__":
    import sys
    metrics, scored, booster = main(sys.argv[1] if len(sys.argv) > 1 else "timesfm")
    print(json.dumps({k: v for k, v in metrics.items() if k != "signal_vs_archetype"}, indent=1))
    print(pd.DataFrame(metrics["signal_vs_archetype"]).fillna(0).astype(int))
    for fut in ["R_base", "R_seasonal", "R_decline", "R_switch", "R_switch_aa"]:
        r = scored[scored.merchant_id == fut]
        if len(r):
            hi = r[r.band == "High"].t.min()
            print(fut, "max score %.0f" % r.score.max(), "first High day", hi,
                  "signals after day 120:", r[r.t >= 130].signal.value_counts().to_dict())
