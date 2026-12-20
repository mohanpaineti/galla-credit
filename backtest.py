"""Portfolio backtest (§7): same merchants, same income paths, same random numbers across arms.

Arms (all applicants, underwritten at origination with observables only):
  today        today's-rule limit + fixed EDI                     (status quo)
  galla_fixed  Galla limit + fixed EDI      × HAZARD_MULT sweep   (isolates the repayment rule)
  galla_flex   Galla limit + flex rule      × HAZARD_MULT sweep

  .venv/bin/python backtest.py [timesfm|baseline]
     → data/backtest.parquet (one row per merchant × arm × hazard), data/ledgers.parquet (hazard 1 ledgers)
  .venv/bin/python backtest.py sweep [timesfm|baseline]
     → reports/holdback_sweep.csv (Galla book and loss at holdback 12–20%; feeds the risk dial)
"""
import sys
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

import config as C
import forecast as F
import loan

DATA = Path(__file__).parent / "data"
HAZARDS = (0.0, 0.5, 1.0, 2.0)
LEDGER_ARMS = {("today", 1.0), ("galla_fixed", 1.0), ("galla_flex", 1.0)}


def load_world():
    m = pd.read_parquet(DATA / "merchants.parquet")
    obs = pd.read_parquet(DATA / "daily.parquet")
    hid = pd.read_parquet(DATA / "hidden.parquet")
    return m, obs, hid


def underwrite(s, qr, fx, aa_income=None):
    """Both limits from data before origination. Galla level = mean TimesFM P40 over the next 30 days.
    aa_income: mean daily bank credits (AA) if the applicant shared statements; else a store-type prior."""
    d0 = s.origin_day
    mean90 = float(qr[d0 - 90:d0].mean())
    p40 = float(fx[(s.merchant_id, 0)][:, 1].mean())
    g = loan.limit(p40, mean90, s.store_type, s.bureau_obligations, s.bureau_score, s.vintage_days,
                   s.active_daily_loans, s.inquiries_30d, aa_mean_credits=aa_income)
    return {"mean_qr": mean90, "p40_level": p40, "galla_limit": g["limit"], "galla_decision": g["decision"],
            "binding": g["binding"], "decline_reasons": "; ".join(g["reasons"]), "today_limit": g["today_limit"]}


def run_merchant(s, o, h, fx, hazards=HAZARDS, keep_ledgers=True, policies=("fixed", "flex"),
                 aa_income=False, salt=""):
    """aa_income: underwrite on the applicant's AA bank credits (studies.py); salt: reseeds behaviour."""
    qr, other, opex = (a.to_numpy(np.float64) for a in (o["qr_inflow"], h["other_income"], h["opex"]))
    d0 = s.origin_day
    post = C.N_DAYS - d0 - C.TENURE_DAYS
    sl = slice(d0, d0 + C.TENURE_DAYS + post)
    aa = float(h["aa_credits_raw"].to_numpy()[d0 - 90:d0].mean()) if aa_income else None
    uw = underwrite(s, qr, fx, aa)
    arms = [("today", uw["today_limit"], "fixed", 1.0)]
    arms += [(f"galla_{p}", uw["galla_limit"], p, hz) for hz in hazards for p in policies]
    rows, ledgers = [], []
    for arm, principal, policy, hz in arms:
        if principal < C.MIN_LOAN:
            rows.append({"merchant_id": s.merchant_id, "arm": arm, "hazard": hz, "booked": False, "principal": 0})
            continue
        df = loan.simulate(principal, qr[sl], other[sl], opex[sl],
                           F.ledger_forecaster(fx, s.merchant_id, qr[sl]), policy=policy,
                           buffer0=s.h_cash_buffer0, hazard_mult=hz,
                           deferral_ok=loan.seasonal_deferral_rule(qr[:d0]),
                           strategic_day=s.h_strategic_day if s.h_strategic_day >= 0 else None,
                           rng=np.random.default_rng(zlib.crc32((s.merchant_id + salt).encode())), post=post)
        out = loan.outcomes(df)
        rows.append({"merchant_id": s.merchant_id, "arm": arm, "hazard": hz, "booked": True,
                     "principal": principal, "total": df.attrs["contract"]["total"],
                     "collected": float(df["collected"].sum()), **out})
        if keep_ledgers and (arm, hz) in LEDGER_ARMS:
            ledgers.append(df.assign(merchant_id=s.merchant_id, arm=arm, day=df["t"] + d0))
    return uw, rows, ledgers


def run(source="timesfm", ids=None):
    m, obs, hid = load_world()
    if ids is not None:
        m = m[m.merchant_id.isin(ids)]
    fx = F.index(F.load(source))
    og, hg = obs.groupby("merchant_id"), hid.groupby("merchant_id")
    uws, rows, ledgers = [], [], []
    for s in m.itertuples():
        uw, r, lg = run_merchant(s, og.get_group(s.merchant_id), hg.get_group(s.merchant_id), fx)
        uws.append({"merchant_id": s.merchant_id, **uw})
        rows += r
        ledgers += lg
    res = pd.DataFrame(rows).merge(pd.DataFrame(uws), on="merchant_id")
    res = res.merge(m[["merchant_id", "h_archetype"]], on="merchant_id")
    res["source"] = source
    lg = pd.concat(ledgers, ignore_index=True)
    lg["event"] = lg["event"].astype("string")
    if ids is None:
        res.to_parquet(DATA / "backtest.parquet")
        lg.to_parquet(DATA / "ledgers.parquet")
    return res, lg


# --------------------------------------------------------------------------- summaries
def portfolio_only(res):
    return res[res.merchant_id.str.startswith("M")]


def _agg(g):
    b = g[g.booked]
    book = b.principal.sum()
    loss = b.unpaid_at_n30.clip(lower=0).sum()
    return pd.Series({
        "loans": len(b), "book": book, "loss_rate": loss / book if book else np.nan,
        "default_rate": b.first_dpd30.notna().mean(), "clean_completion": b.clean_completion.mean(),
        "stress_days": b.stress_days.mean(), "squeeze_days": b.squeeze_days.mean(),
        "bounces": b.bounces.mean(), "npv": b.npv_collections.sum(), "collected": b.collected.sum(),
    })


def policy_table(res, hazard=1.0):
    r = portfolio_only(res)
    r = r[(r.hazard == hazard) & r.arm.isin(["galla_fixed", "galla_flex"])]
    t = r.groupby("arm").apply(_agg, include_groups=False).T
    t.loc["npv_gap_pct"] = [0.0, (t.loc["npv", "galla_fixed"] - t.loc["npv", "galla_flex"])
                            / t.loc["book", "galla_fixed"]]
    return t


def hazard_table(res):
    r = portfolio_only(res)
    r = r[r.arm.isin(["galla_fixed", "galla_flex"])]
    return r.groupby(["hazard", "arm"]).apply(_agg, include_groups=False)[
        ["loss_rate", "default_rate", "squeeze_days", "bounces"]].unstack("arm")


def archetype_table(res, hazard=1.0):
    r = portfolio_only(res)
    r = r[(r.hazard == hazard)]
    return r.groupby(["h_archetype", "arm"]).apply(_agg, include_groups=False)[
        ["loans", "loss_rate", "default_rate", "squeeze_days", "bounces"]].unstack("arm")


def underwriting_table(res):
    r = portfolio_only(res)
    n = r.merchant_id.nunique()
    today = _agg(r[(r.arm == "today")])
    galla = _agg(r[(r.arm == "galla_flex") & (r.hazard == 1.0)])
    return pd.DataFrame({"today": today, "galla": galla}).T.assign(approval_rate=lambda d: d.loans / n)


def holdback_sweep(source="timesfm", holdbacks=(0.12, 0.14, 0.16, 0.18, 0.20)):
    """Galla limit + flex at several holdbacks (hazard 1): book and loss rate, to read uplift at equal loss."""
    m, obs, hid = load_world()
    m = m[m.merchant_id.str.startswith("M")]
    fx = F.index(F.load(source))
    og, hg = obs.groupby("merchant_id"), hid.groupby("merchant_id")
    base = C.HOLDBACK
    rows = []
    try:
        for hb in holdbacks:
            C.HOLDBACK = hb
            for s in m.itertuples():
                _, r, _ = run_merchant(s, og.get_group(s.merchant_id), hg.get_group(s.merchant_id), fx,
                                       hazards=(1.0,), keep_ledgers=False)
                rows += [{**x, "holdback": hb} for x in r if x["arm"] == "galla_flex"]
    finally:
        C.HOLDBACK = base
    r = pd.DataFrame(rows)
    return r.groupby("holdback").apply(_agg, include_groups=False)[["loans", "book", "loss_rate", "default_rate"]]


def _check(res):
    """Invariants that must hold whatever the calibration."""
    b = res[res.booked]
    full = b[b.arm.str.startswith("galla") & b.clean_completion]
    assert (np.abs(full.total - full.collected) < 2).all(), "a clean loan must collect exactly the contract total"
    r = portfolio_only(res)
    a = r[r.merchant_id == r.merchant_id.iloc[0]]
    assert a[a.arm.str.startswith("galla") & a.booked].principal.nunique() <= 1, "same principal across galla arms"
    anil = res[res.merchant_id == "A_anil"]
    if len(anil):
        assert anil.galla_limit.iloc[0] == 0 and anil.today_limit.iloc[0] > 0, "Anil: Galla declines, today approves"
    rb = res[res.merchant_id == "R_base"]
    if len(rb):
        print("Ramesh limit", rb.galla_limit.iloc[0], "today", rb.today_limit.iloc[0])


if __name__ == "__main__":
    if sys.argv[1:2] == ["sweep"]:             # backtest.py sweep [source] → reports/holdback_sweep.csv
        sw = holdback_sweep(sys.argv[2] if len(sys.argv) > 2 else "timesfm").reset_index()
        sw["book_cr"] = sw.book / 1e7
        (Path(__file__).parent / "reports").mkdir(exist_ok=True)
        sw.to_csv(Path(__file__).parent / "reports" / "holdback_sweep.csv", index=False)
        print(sw.round(4).to_string(index=False))
        sys.exit()
    src = sys.argv[1] if len(sys.argv) > 1 else "timesfm"
    res, lg = run(src)
    _check(res)
    pd.set_option("display.width", 200)
    print("source:", res.source.iloc[0], "| merchants", res.merchant_id.nunique(), "| ledger rows", len(lg))
    print("\nPolicy (Galla limit, hazard 1):\n", policy_table(res).round(3))
    print("\nHazard sensitivity:\n", hazard_table(res).round(3))
    print("\nBy archetype:\n", archetype_table(res).round(3))
    print("\nUnderwriting:\n", underwriting_table(res).round(3))
