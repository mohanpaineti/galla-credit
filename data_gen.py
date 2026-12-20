"""Synthetic merchant world (§2). Hidden truth drives outcomes; models only ever see observable columns.

Writes:
  data/merchants.parquet  static + origination info (hidden params prefixed `h_`)
  data/daily.parquet      observables Paytm could see (QR, txns, payers, ticket, calendar, masked AA credits)
  data/hidden.parquet     hidden daily truth (true income, other income, opex) — backtest/ledger only

Run: .venv/bin/python data_gen.py          (full world + quick fixed-vs-flex calibration on 300 loans)
"""
from pathlib import Path

import numpy as np
import pandas as pd

import config as C
import loan

OUT = Path(__file__).parent / "data"
DATES = pd.date_range(C.START_DATE, periods=C.N_DAYS)

FESTIVALS = {  # date -> (name, uplift scale); window ramps up over the days before
    "Diwali": ["2024-11-01", "2025-10-20", "2026-11-08"],
    "Dussehra": ["2024-10-12", "2025-10-02", "2026-10-20"],
    "Eid": ["2024-04-10", "2025-03-31", "2026-03-20"],
    "Ugadi/Gudi Padwa": ["2024-04-09", "2025-03-30", "2026-03-19"],
    "Sankranti": ["2024-01-14", "2025-01-14", "2026-01-14"],
    "Holi": ["2024-03-25", "2025-03-14", "2026-03-04"],
    "Ganesh Chaturthi": ["2024-09-07", "2025-08-27", "2026-09-14"],
    "Onam": ["2024-09-15", "2025-09-05", "2026-08-26"],  # Kerala only
}
CITIES = {  # city: (monsoon months, monsoon strength 0..1, Kerala?)
    "Hyderabad": ((6, 7, 8, 9), 0.7, False), "Pune": ((6, 7, 8, 9), 0.9, False),
    "Jaipur": ((7, 8), 0.5, False), "Lucknow": ((7, 8, 9), 0.7, False),
    "Kochi": ((6, 7, 8), 1.0, True), "Ludhiana": ((7, 8), 0.5, False),
    "Bhopal": ((7, 8, 9), 0.7, False), "Chennai": ((10, 11), 0.8, False),
}
ARCHETYPES = {  # share (tuned so the fixed-policy default rate lands in 5–10%)
    "stable": 0.60, "seasonal": 0.15, "decline": 0.08, "channel_shift": 0.06,
    "decline_shift": 0.04, "over_leveraged": 0.04, "strategic": 0.03,
}


def calendar(city):
    months, strength, kerala = CITIES[city]
    d = DATES
    weekday = np.array([0.95, 0.9, 0.9, 0.95, 1.0, 1.1, 1.2])[d.day_of_week]
    monthend = np.where(d.day <= 5, 1.1, np.where(d.day >= 25, 0.93, 1.0))
    monsoon = np.asarray(d.month.isin(months))
    fest = np.zeros(len(d))
    for name, days in FESTIVALS.items():
        if name == "Onam" and not kerala:
            continue
        for day in pd.to_datetime(days):
            k = (day - d[0]).days
            if 0 <= k < len(d):
                lo = max(0, k - 7)
                fest[lo:k + 1] = np.maximum(fest[lo:k + 1], np.linspace(0.3, 1, k + 1 - lo))
    return weekday * monthend, monsoon, strength, fest


def ramp(n, start, length, depth):
    """1 before start, linear to (1-depth) over `length` days, then flat."""
    t = np.arange(n)
    return 1 - depth * np.clip((t - start) / max(length, 1), 0, 1)


def merchant(i, rng, archetype=None, city=None, store_type=None, overrides=None):
    o = overrides or {}
    archetype = archetype or rng.choice(list(ARCHETYPES), p=list(ARCHETYPES.values()))
    city = city or rng.choice(list(CITIES))
    store_type = store_type or ("kirana" if rng.random() < 0.7 else "food")
    n = C.N_DAYS
    origin = int(o.get("origin", rng.integers(*C.ORIGIN_RANGE)))
    base = float(o.get("base", np.clip(rng.lognormal(np.log(3000 / 0.55), 0.6), 900, 35000)))
    digital = float(o.get("digital", rng.uniform(0.4, 0.8)))
    paytm0 = float(o.get("paytm0", rng.uniform(0.5, 0.9)))
    margin = float(o.get("margin", rng.uniform(0.10, 0.16)))
    ticket0 = rng.uniform(80, 250)

    wk, monsoon, mstrength, fest = calendar(city)
    seasonal = archetype == "seasonal"
    mdepth = rng.uniform(0.35, 0.6) if seasonal else rng.uniform(0.05, 0.25)
    fup = rng.uniform(1.0, 1.5) if seasonal else rng.uniform(0.3, 0.8)
    mdepth, fup = o.get("mdepth", mdepth), o.get("fup", fup)
    season = (1 - mdepth * mstrength * monsoon) * (1 + fup * fest)
    trend = (1 + rng.normal(0.05, 0.05)) ** (np.arange(n) / 365)
    expected = base * trend * wk * season          # what the merchant plans costs around
    shock = np.ones(n)
    paytm = np.full(n, paytm0)
    t_shock = int(origin + rng.integers(40, 260))
    strategic_day = None
    if archetype in ("decline", "decline_shift"):
        shock *= ramp(n, t_shock, rng.integers(20, 120), rng.uniform(0.35, 0.7))
    if archetype in ("channel_shift", "decline_shift"):
        paytm *= ramp(n, t_shock + (0 if archetype == "channel_shift" else 20), rng.integers(7, 40),
                      rng.uniform(0.4, 0.7))
    if archetype == "stable" and rng.random() < 0.12:  # temporary dip that recovers (overlap with decline)
        s, L = t_shock, int(rng.integers(14, 56))
        shock[s:s + L] *= 1 - rng.uniform(0.3, 0.5)
    if archetype == "strategic":
        strategic_day = int(rng.integers(60, 250))
    if "shock_fn" in o:
        shock, paytm = o["shock_fn"](shock, paytm, origin, monsoon * mstrength)

    true_income = expected * shock * rng.lognormal(0, 0.18, n)
    qr = true_income * digital * paytm * rng.lognormal(0, 0.05, n)
    other_income = true_income - qr
    other_debt = 0.0
    if archetype == "over_leveraged":
        other_debt = base * rng.uniform(0.10, 0.18)
        margin = rng.uniform(0.06, 0.10)
    # Daily cash need: sticky to *expected* sales (stock, rent, wages don't fall with a bad week).
    fixed = rng.uniform(*C.FIXED_COST_SHARE)
    fixed = o.get("fixed", fixed)
    level = expected[max(origin - 365, 0):origin].mean()
    opex = (1 - margin) * (fixed * level * trend / trend[origin] + (1 - fixed) * expected) + other_debt

    distress = np.clip(shock, 0.2, 1)
    ticket = ticket0 * (0.7 + 0.3 * distress) * rng.lognormal(0, 0.08, n)   # distress: smaller baskets
    if archetype in ("channel_shift", "decline_shift"):  # sometimes the switch is small-ticket first
        ticket *= np.where(paytm < paytm0 * 0.95, rng.uniform(0.93, 1.0), 1.0)
    txn = np.maximum(np.round(qr / ticket), 0)
    payers = np.round(txn * rng.uniform(0.6, 0.8) * rng.lognormal(0, 0.05, n))

    cash_dep = rng.uniform(0.1, 0.4)
    aa = true_income * (digital + (1 - digital) * cash_dep) * rng.lognormal(0, 0.06, n)
    aa_consent = origin if (o.get("aa_consent", rng.random() < C.AA_CONSENT_SHARE)) else -1
    aa_consent = o.get("aa_consent_day", aa_consent)

    over = archetype == "over_leveraged"
    static = {
        "merchant_id": o.get("id", f"M{i:04d}"), "city": city, "store_type": store_type, "origin_day": origin,
        "origin_date": DATES[origin].date(),
        "vintage_days": int(o.get("vintage", rng.integers(200, 3000))),
        "bureau_score": int(o.get("bureau", np.clip(rng.normal(720 - 40 * over, 45), 560, 850))),
        "active_daily_loans": int(rng.integers(1, 4) if over else (rng.random() < 0.1)),
        "inquiries_30d": int(rng.integers(2, 6) if over else rng.poisson(0.5)),
        "bureau_obligations": float(other_debt * rng.lognormal(0, 0.15) if over else 0.0),
        "aa_consent_day": aa_consent,
        "h_archetype": archetype, "h_digital": digital, "h_paytm0": paytm0, "h_margin": margin,
        "h_shock_day": t_shock if archetype not in ("stable", "seasonal", "over_leveraged") else -1,
        "h_strategic_day": strategic_day if strategic_day is not None else -1,
        "h_other_debt": other_debt, "h_cash_buffer0": float(opex[origin - 7:origin].sum() * rng.uniform(0.5, 2)),
    }
    static.update(o.get("static", {}))
    obs = pd.DataFrame({
        "merchant_id": static["merchant_id"], "day": np.arange(n), "date": DATES,
        "qr_inflow": qr.astype("float32"), "txn_count": txn.astype("int32"),
        "unique_payers": payers.astype("int32"), "avg_ticket": (qr / np.maximum(txn, 1)).astype("float32"),
        "festival": fest.astype("float32"), "monsoon": monsoon,
        "aa_bank_credits": np.where(np.arange(n) >= aa_consent if aa_consent >= 0 else False, aa, np.nan
                                    ).astype("float32"),
    })
    hid = pd.DataFrame({
        "merchant_id": static["merchant_id"], "day": np.arange(n),
        "true_income": true_income.astype("float32"), "other_income": other_income.astype("float32"),
        "opex": opex.astype("float32"), "paytm_share": paytm.astype("float32"),
        # AA fetch returns past statements too: usable for any day once t >= aa_consent_day (risk.py gates it)
        "aa_credits_raw": aa.astype("float32"),
    })
    return static, obs, hid


RAMESH_ORIGIN = 421            # 2025-02-25
SHOCK_DAY = 120                # tenure day the futures diverge (late June)
SHOCK_DAYS = {"decline": 40}   # a genuine decline starts earlier (April) and is gradual
RAMESH_FUTURES = {             # id suffix: (hidden label, what happens after SHOCK_DAY)
    "base": "stable", "seasonal": "seasonal", "decline": "decline",
    "switch": "channel_shift", "switch_aa": "channel_shift",
}


def _ramesh_shock(future):
    def fn(shock, paytm, origin, monsoon):
        t, s0 = np.arange(len(shock)), origin + SHOCK_DAY
        if future == "base":       # a good year: mild monsoon (15%), unlike last year's 40%. A/B/C get the
            # usual deep monsoon; A follows it, B and C fall below it (that's what tells them apart).
            this_year = (t >= origin) & (t < origin + 365)
            shock = shock * np.where(this_year, (1 - 0.15 * monsoon) / (1 - 0.57 * monsoon), 1.0)
        if future == "decline":
            shock = shock * ramp(len(shock), origin + SHOCK_DAYS["decline"], 90, 0.45)
        if future.startswith("switch"):
            paytm = paytm * ramp(len(paytm), s0, 10, 0.45)
        return shock, paytm
    return fn


def ramesh(future, base=None, **extra):
    """Hand-crafted demo merchant (§0): Hyderabad kirana, same seeded history, five futures."""
    o = {"id": f"R_{future}", "origin": RAMESH_ORIGIN, "digital": 0.6, "paytm0": 0.9, "margin": 0.12, "fixed": 0.25,
         "mdepth": 0.57, "fup": 0.6, "vintage": 2190, "bureau": 742, "aa_consent": False,
         "base": base or 5200.0, "shock_fn": _ramesh_shock(future),
         "static": {"active_daily_loans": 0, "inquiries_30d": 0, "bureau_obligations": 0.0,
                    "name": "Ramesh Kirana Store",
                    "h_shock_day": RAMESH_ORIGIN + SHOCK_DAYS.get(future, SHOCK_DAY)}}
    o.update(extra)
    if future == "switch_aa":
        o["aa_consent_day"] = RAMESH_ORIGIN + SHOCK_DAY + 16
    s, ob, h = merchant(0, np.random.default_rng(7), archetype="seasonal", city="Hyderabad",
                        store_type="kirana", overrides=o)
    s["h_archetype"] = RAMESH_FUTURES.get(future, "custom")
    return s, ob, h


def ramesh_all():
    # Scale base so Ramesh's 90-day average Paytm QR before the loan is exactly ₹2,800 (§0).
    _, ob, _ = ramesh("base")
    base = 5200.0 * 2800 / ob["qr_inflow"].iloc[RAMESH_ORIGIN - 90:RAMESH_ORIGIN].mean()
    return [ramesh(f, base) for f in RAMESH_FUTURES]


def anil():
    """Over-leveraged applicant (§2 TODO): 2 other daily loans, thin margin — Galla declines, today approves."""
    o = {"id": "A_anil", "origin": 430, "base": 5500.0, "digital": 0.6, "paytm0": 0.9, "vintage": 1500,
         "bureau": 700, "static": {"active_daily_loans": 2, "inquiries_30d": 3, "bureau_obligations": 900.0,
                                   "name": "Anil Mobile Point"}}
    return merchant(0, np.random.default_rng(11), archetype="over_leveraged", city="Lucknow",
                    store_type="kirana", overrides=o)


def generate(n_merchants=C.N_MERCHANTS, seed=C.SEED):
    rng = np.random.default_rng(seed)
    out = [merchant(i, rng) for i in range(1, n_merchants + 1)] + ramesh_all() + [anil()]
    m = pd.DataFrame([s for s, _, _ in out])
    obs = pd.concat([o for _, o, _ in out], ignore_index=True)
    hid = pd.concat([h for _, _, h in out], ignore_index=True)
    return m, obs, hid


# --------------------------------------------------------------------------- loans
def baseline_forecaster(qr_hist):
    """P40 proxy: 0.9 × mean of the last 28 observed days. Stand-in until TimesFM forecasts exist."""
    def fc(t, h, seen):
        recent = np.concatenate([qr_hist, seen])[-28:]
        return np.full(h, 0.9 * recent.mean())
    return fc


def book_loan(s, o, h, policy, limit_rule="galla", hazard_mult=C.HAZARD_MULT, seed=0):
    """Underwrite at origination with pre-loan observables only, then run the ledger."""
    d0 = s["origin_day"]
    hist = o["qr_inflow"].to_numpy()[:d0]
    mean90, p40 = hist[-90:].mean(), np.quantile(hist[-90:], 0.4)
    if limit_rule == "today":
        amount = loan.limit_today(mean90, s["bureau_score"])
    else:
        amount = loan.limit(p40, mean90, s["store_type"], s["bureau_obligations"], s["bureau_score"],
                            s["vintage_days"], s["active_daily_loans"], s["inquiries_30d"])["limit"]
    if amount < C.MIN_LOAN:
        return None
    post = C.N_DAYS - d0 - C.TENURE_DAYS
    sl = slice(d0, d0 + C.TENURE_DAYS + post)
    df = loan.simulate(amount, o["qr_inflow"].to_numpy()[sl], h["other_income"].to_numpy()[sl],
                       h["opex"].to_numpy()[sl], baseline_forecaster(hist), policy=policy,
                       buffer0=s["h_cash_buffer0"], hazard_mult=hazard_mult,
                       strategic_day=s["h_strategic_day"] if s["h_strategic_day"] >= 0 else None,
                       rng=np.random.default_rng(seed), post=post)
    return {"principal": amount, **loan.outcomes(df)}


def calibrate(m, obs, hid, n=300):
    """Hour-10 check: realised default rate under today's rule + fixed EDI, and fixed vs flex direction."""
    rows = []
    og, hg = obs.groupby("merchant_id"), hid.groupby("merchant_id")
    for _, s in m.head(n).iterrows():
        o, h = og.get_group(s["merchant_id"]), hg.get_group(s["merchant_id"])
        for rule, policy in (("today", "fixed"), ("galla", "fixed"), ("galla", "flex")):
            r = book_loan(s, o, h, policy, rule, seed=int(s["merchant_id"][1:]))
            if r:
                rows.append({"archetype": s["h_archetype"], "arm": f"{rule}+{policy}", **r})
    r = pd.DataFrame(rows)
    r["default"] = r["first_dpd30"].notna()
    r["loss"] = r["unpaid_at_n90"].clip(lower=0)
    summary = r.groupby("arm").agg(loans=("default", "size"), default_rate=("default", "mean"),
                                   loss_rate=("loss", "sum"), book=("principal", "sum"),
                                   squeeze=("squeeze_days", "mean"), bounces=("bounces", "mean"))
    summary["loss_rate"] = summary["loss_rate"] / summary["book"]
    print(summary.round(3).to_string())
    print(r[r.arm == "today+fixed"].groupby("archetype")["default"].agg(["size", "mean"]).round(2).to_string())
    return r


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    m, obs, hid = generate()
    m.to_parquet(OUT / "merchants.parquet")
    obs.to_parquet(OUT / "daily.parquet")
    hid.to_parquet(OUT / "hidden.parquet")
    print(f"{len(m)} merchants, {len(obs):,} daily rows; archetypes:",
          m["h_archetype"].value_counts().to_dict())
    calibrate(m, obs, hid)
