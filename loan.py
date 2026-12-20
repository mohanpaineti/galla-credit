"""Limit engine, EDI maths, flexible repayment rule and the daily ledger simulator.

Self-check: .venv/bin/python loan.py
"""
from collections import deque
import math

import numpy as np
import pandas as pd

import config as C


# --------------------------------------------------------------------------- EDI
def edi_factor(n=C.TENURE_DAYS, rate=C.INTEREST_PA):
    r = rate / 365
    return r / (1 - (1 + r) ** -n)


def edi(principal, n=C.TENURE_DAYS, rate=C.INTEREST_PA):
    return principal * edi_factor(n, rate)


def contract(principal, n=C.TENURE_DAYS):
    """Disclosed contract numbers (KFS). Total is the same for fixed and flex (D2)."""
    e = edi(principal, n)
    return {
        "principal": principal,
        "tenure_days": n,
        "edi": e,
        "total": e * n,
        "floor": C.FLOOR_MULT * e,
        "cap": C.CAP_MULT * e,
        "k_rupees": C.K_EDI * e,
        "sweep_cap": C.SWEEP_CAP,
        "apr_incl_fee": kfs_apr(principal, e, n),
    }


def kfs_apr(principal, daily, n):
    """Annualised rate where the borrower receives principal − fee and pays `daily` for n days."""
    net = principal * (1 - C.PROCESSING_FEE_PCT)
    lo, hi = 0.0, 5.0
    for _ in range(100):  # bisection on the annual rate
        mid = (lo + hi) / 2
        r = mid / 365
        pv = daily * (1 - (1 + r) ** -n) / r
        lo, hi = (mid, hi) if pv > net else (lo, mid)
    return (lo + hi) / 2


# --------------------------------------------------------------------------- limits
def _round_down(x):
    return max(0, math.floor(x / C.ROUND_TO) * C.ROUND_TO)


def limit_today(mean_qr, bureau_score, requested=C.REQUESTED_DEFAULT):
    """Assumed proxy for today's rule-based limit: 1.5 × monthly avg QR, bureau cutoff, no stacking check."""
    if bureau_score < C.BUREAU_CUTOFF:
        return 0
    return _round_down(min(C.TODAY_RULE_MONTHS * 30 * mean_qr, requested))


def limit(p40_level, mean_qr, store_type="kirana", bureau_obligations=0.0, bureau_score=720,
          vintage_days=365, active_daily_loans=0, inquiries_30d=0,
          requested=C.REQUESTED_DEFAULT, aa_mean_credits=None, seasonal_adj=1.0):
    """Galla limit (§4). Returns decision, limit, binding constraint and plain-language reasons."""
    f = edi_factor()
    level = p40_level * seasonal_adj
    capacity = C.HOLDBACK * level - bureau_obligations
    total_income = aa_mean_credits if aa_mean_credits else mean_qr / C.DIGITAL_SHARE_PRIOR[store_type]
    margin_room = C.MARGIN * total_income - bureau_obligations

    caps = {
        "settlement holdback (20% of conservative Paytm income)": capacity / f,
        "affordability (12% margin on estimated total sales)": margin_room / f,
        "policy cap (2 × monthly Paytm income)": C.POLICY_CAP_MONTHS * 30 * mean_qr,
        "amount requested": requested,
    }
    binding = min(caps, key=caps.get)
    amount = _round_down(caps[binding])

    declines = []
    if bureau_score < C.BUREAU_CUTOFF:
        declines.append(f"credit score {bureau_score} below {C.BUREAU_CUTOFF}")
    if vintage_days < C.MIN_VINTAGE_DAYS:
        declines.append(f"business history {vintage_days} days, need {C.MIN_VINTAGE_DAYS}")
    if active_daily_loans >= C.STACKING_MAX_LOANS:
        declines.append(f"already repaying {active_daily_loans} other daily loans")
    if inquiries_30d >= C.STACKING_MAX_INQUIRIES:
        declines.append(f"{inquiries_30d} loan applications in the last 30 days")
    if capacity <= 0 or margin_room <= 0:
        declines.append(f"existing loan payments (₹{bureau_obligations:,.0f}/day) already use the room in "
                        f"your sales (₹{level:,.0f}/day expected)")
    if not declines and amount < C.MIN_LOAN:
        declines.append(f"affordable amount ₹{amount:,} is below the minimum loan ₹{C.MIN_LOAN:,}")

    if declines:
        decision, amount = "decline", 0
    elif amount < requested:
        decision = "reduce"
    else:
        decision = "approve"
    return {
        "decision": decision,
        "limit": amount,
        "binding": None if declines else binding,
        "reasons": declines,
        "caps": {k: round(v) for k, v in caps.items()},
        "edi": edi(amount) if amount else 0.0,
        "today_limit": limit_today(mean_qr, bureau_score, requested),
    }


# --------------------------------------------------------------------------- flex rule
def flex_week(remaining, days_left, p40_week, level0, lag, e_ref, allow_deferral=True):
    """Dues for the next re-plan window (§5.2): spread what's left of the fixed total, shaped by the forecast."""
    e_t = remaining / max(days_left, 1)
    w = np.clip(np.asarray(p40_week, float) / level0, C.W_MIN, C.W_MAX)
    if not allow_deferral or lag >= C.K_EDI * e_ref or days_left <= C.WINDOW_CLOSE_DAYS:
        w = np.maximum(w, 1.0)  # no (more) deferral; catch-up on busy days still applies
    # Floor/cap are disclosed on the reference EDI so the KFS numbers are exact.
    return np.clip(e_t * w, C.FLOOR_MULT * e_ref, C.CAP_MULT * e_ref)


def seasonal_deferral_rule(pre_loan_qr):
    """Flex may lower dues only for a dip that happened last year too (§5 v6): Paytm QR over the last
    28 days >= SIGNAL_YOY_MIN x the same 28 days last year. An unusual fall goes to lender review instead
    of open-ended deferral. Observable data only: pre-loan history + what the lender saw since."""
    pre = np.asarray(pre_loan_qr, float)

    def ok(t, seen):
        x = np.concatenate([pre, seen])
        d = len(x)
        if d - 364 < 28:
            return False                      # no last-year data: no seasonal evidence
        return x[-28:].mean() >= C.SIGNAL_YOY_MIN * x[d - 364 - 28:d - 364].mean()
    return ok


# --------------------------------------------------------------------------- ledger
MONTHLY = ("seasonal_monthly", "monthly_emi")

def simulate(principal, qr, other, opex, forecast_fn, policy="flex", level0=None,
             buffer0=None, buffer_cap=None, deferral_ok=None, hazard_mult=C.HAZARD_MULT, strategic_day=None, rng=None,
             n=C.TENURE_DAYS, post=C.POST_MATURITY_DAYS):
    """Daily ledger for one loan (§2.6, §5.4).

    qr, other, opex: arrays over the tenure + post-maturity days (index 0 = first day of the loan).
      qr    = Paytm QR settlement (the only part the lender can sweep)
      other = other-UPI + cash income landing in the merchant's bank/cash (hidden from the lender)
      opex  = merchant's daily cash need (hidden)
    forecast_fn(t, horizon, qr_seen) -> P40 forecast of Paytm QR for days t..t+horizon-1; qr_seen = observed
      Paytm QR on loan days before t (after any dodge), so forecasts react to what the lender sees.
    policy: "fixed" | "flex" | "pct_settlement" | "seasonal_monthly" | "monthly_emi".
      monthly arms accrue the fixed/flex daily dues and collect them once every 30 days by AutoPay only
      (no settlement sweep); the merchant keeps the accrued amount as savings on top of the cash cushion.
    Behaviour: repeated squeeze days raise a hazard of dodging the sweep (moving QR) or closing.
    """
    rng = rng or np.random.default_rng(0)
    qr, other, opex = (np.array(a, float).copy() for a in (qr, other, opex))
    days = n + post
    c = contract(principal, n)
    e_ref, total = c["edi"], c["total"]
    level0 = level0 or max(float(np.mean(forecast_fn(0, 30, qr[:0]))), 1.0)
    pct = C.PCT_SETTLEMENT or e_ref / max(qr[:n].mean(), 1.0)
    buffer_cap = buffer_cap or C.BUFFER_DAYS * opex[:30].mean()
    buffer = min(opex[:7].sum() if buffer0 is None else buffer0, buffer_cap)

    monthly = policy in MONTHLY
    accrued = 0.0            # monthly arms: dues accrued since the last collection (merchant's savings)
    queue = deque()          # unpaid dues [day, amount], FIFO
    paid = 0.0
    week_dues = np.zeros(0)
    squeeze_hist = deque(maxlen=C.SQUEEZE_WINDOW)
    event, autopay_on = None, True
    rows = []

    for t in range(days):
        if strategic_day is not None and t == strategic_day:
            autopay_on = False
            event = event or "strategic"
            qr[t:] *= 1 - C.STRATEGIC_DODGE
        in_tenure = t < n
        remaining = total - paid - sum(a for _, a in queue) - accrued

        # --- today's due
        if not in_tenure or remaining <= 0.5:
            due = 0.0
        elif policy in ("fixed", "monthly_emi"):
            due = min(e_ref, remaining)
        elif policy == "pct_settlement":
            due = min(pct * qr[t], remaining) if t < n - 1 else remaining
        else:
            if t % C.REPLAN_DAYS == 0:
                h = min(C.REPLAN_DAYS, n - t)
                lag = (t * e_ref) - paid
                allow = deferral_ok is None or deferral_ok(t, qr[:t])
                week_dues = flex_week(remaining, n - t, forecast_fn(t, h, qr[:t]), level0, lag, e_ref, allow)
            due = min(week_dues[t % C.REPLAN_DAYS], remaining)
            if t == n - 1:
                due = remaining  # last day: whatever is left is due (and becomes overdue if unpaid)
        if monthly and in_tenure:  # collect what accrued every 30 days and at maturity
            accrued += due
            due = accrued if (t % 30 == 29 or t == n - 1) else 0.0
            accrued -= due
        if due > 0:
            queue.append([t, due])
        owed = sum(a for _, a in queue)

        # --- collection: capped sweep from Paytm settlement, then AutoPay from the bank
        sweep = 0.0 if monthly else min(C.SWEEP_CAP * qr[t], owed)
        buffer += qr[t] - sweep + other[t]
        rest = owed - sweep
        autopay, bounce = 0.0, False
        if rest > 0.5:
            if autopay_on and buffer >= rest:
                autopay, buffer = rest, buffer - rest
            else:
                bounce = True   # UPI AutoPay is all-or-nothing
        collected = sweep + autopay
        paid += collected
        left = collected
        while queue and left > 1e-6:  # FIFO allocation
            take = min(queue[0][1], left)
            queue[0][1] -= take
            left -= take
            if queue[0][1] <= 1e-6:
                queue.popleft()
        overdue = sum(a for _, a in queue)
        dpd = t - queue[0][0] if queue and overdue > 1 else 0

        # --- merchant spends on the business; squeeze if cash can't cover it
        squeeze = buffer < opex[t]
        buffer = min(max(buffer - opex[t], 0.0), buffer_cap + accrued)  # surplus above cushion (+ savings) goes home
        squeeze_hist.append(squeeze)

        # --- behavioural response (hidden)
        if event is None and in_tenure and sum(squeeze_hist) >= C.SQUEEZE_MIN:
            p = C.HAZARD_BASE * hazard_mult * sum(squeeze_hist) / C.SQUEEZE_WINDOW
            if rng.random() < p:
                if rng.random() < C.P_DODGE:
                    event = "dodge"
                    autopay_on = False  # moving QR to dodge the sweep comes with a revoked/empty mandate
                    moved = qr[t + 1:] * C.DODGE_SHARE
                    qr[t + 1:] -= moved
                    other[t + 1:] += moved
                else:
                    event = "closure"
                    qr[t + 1:] = other[t + 1:] = 0.0

        rows.append((t, due, sweep, autopay, collected, bounce, overdue, dpd, paid,
                     min((t + 1) * e_ref, total), squeeze, qr[t], other[t], buffer, event))

    df = pd.DataFrame(rows, columns=[
        "t", "due", "sweep", "autopay", "collected", "bounce", "overdue", "dpd", "paid_cum",
        "ref_paid_cum", "squeeze", "qr", "other", "buffer", "event"])
    df["lag"] = (df["ref_paid_cum"] - df["paid_cum"]).clip(lower=0)
    df.attrs.update(contract=c, policy=policy)
    return df


def outcomes(df, rate=C.INTEREST_PA):
    """Policy-neutral outcomes (§7.1) + operational DPD view."""
    c = df.attrs["contract"]
    n, total, e_ref = c["tenure_days"], c["total"], c["edi"]
    r = rate / 365
    disc = (1 + r) ** -df["t"].to_numpy()
    first = lambda mask: int(df.loc[mask, "t"].iloc[0]) if mask.any() else None
    tenure = df["t"] < n
    return {
        "unpaid_at_n30": total - df.loc[df["t"] == min(n + 29, len(df) - 1), "paid_cum"].iloc[0],
        "unpaid_at_n90": total - df["paid_cum"].iloc[-1],
        "econ_delinquent": bool((df["lag"] >= 30 * e_ref).any()),
        "npv_collections": float((df["collected"] * disc).sum()),
        "stress_days": int(((df["due"] > 0.3 * (df["qr"] + df["other"])) & tenure).sum()),
        "squeeze_days": int((df["squeeze"] & tenure).sum()),
        "bounces": int(df["bounce"].sum()),
        "first_dpd30": first(df["dpd"] >= C.DPD_EVENT),
        "first_dpd7": first(df["dpd"] >= C.DPD_EARLY),
        "clean_completion": bool(df["paid_cum"].iloc[min(n + 29, len(df) - 1)] >= total - 1
                                 and (df["dpd"] < C.DPD_EVENT).all()),
        "event": next((e for e in df["event"] if isinstance(e, str)), None),
    }


def print_demo_numbers():
    """The §0 table, generated from code. Slides copy from this output."""
    r = limit(p40_level=2400, mean_qr=2800)
    c = contract(r["limit"])
    c2 = contract(200_000)
    print(f"EDI factor (24% p.a., 365 d): {edi_factor():.7f}")
    print(f"₹2L reference: EDI ₹{c2['edi']:.2f}/day, total ₹{c2['total']:,.0f}")
    print(f"Ramesh: decision={r['decision']} limit ₹{r['limit']:,} (binding: {r['binding']}); "
          f"today's rule ₹{r['today_limit']:,}")
    print(f"Ramesh EDI ₹{c['edi']:.2f}, floor ₹{c['floor']:.0f}, cap ₹{c['cap']:.0f}, "
          f"K ₹{c['k_rupees']:,.0f}, total ₹{c['total']:,.0f}, KFS APR incl. fee {c['apr_incl_fee']:.1%}")


# --------------------------------------------------------------------------- self-check
def _check():
    # EDI and limits (§0)
    assert abs(edi(200_000) - 616.51) < 0.01
    r = limit(p40_level=2400, mean_qr=2800)
    assert (r["decision"], r["limit"], r["today_limit"]) == ("reduce", 155_000, 125_000), r
    assert r["binding"].startswith("settlement holdback"), r["binding"]
    stacked = limit(p40_level=2600, mean_qr=3000, active_daily_loans=2, bureau_obligations=900,
                    bureau_score=700)
    assert stacked["decision"] == "decline" and stacked["today_limit"] > 0, stacked
    c = contract(155_000)
    assert round(c["edi"]) == 478 and round(c["total"]) == 174_394

    # Ledger on a seasonal merchant: dip in the middle of the loan, an oracle-ish forecast.
    n, post = C.TENURE_DAYS, C.POST_MATURITY_DAYS
    t = np.arange(n + post)
    season = 1 - 0.7 * np.exp(-((t - 150) / 35) ** 2) + 0.35 * np.exp(-((t - 280) / 15) ** 2)
    qr = 2800 * season
    other = 0.3 * qr
    opex = 0.8 * (qr + other)
    fc = lambda s, h, seen: 0.9 * qr[s:s + h]
    res = {}
    for policy in ("fixed", "flex", "pct_settlement", "seasonal_monthly", "monthly_emi"):
        df = simulate(155_000, qr, other, opex, fc, policy=policy, hazard_mult=0,
                      rng=np.random.default_rng(1))
        res[policy] = (df, outcomes(df))
    fx, flx = res["fixed"][1], res["flex"][1]
    for p in ("pct_settlement", "seasonal_monthly", "monthly_emi"):
        assert abs(res[p][1]["unpaid_at_n30"]) < 1, (p, res[p][1])
    mo = res["monthly_emi"][0]
    assert (mo["sweep"] == 0).all() and (mo.loc[mo["t"] < n, "due"] > 0).sum() == 13, "monthly: 13 AutoPay dues"
    df = res["flex"][0]
    cap = contract(155_000)
    assert (df["sweep"] <= C.SWEEP_CAP * df["qr"] + 1e-6).all(), "sweep cap violated"
    dues = df.loc[(df["t"] < n - 1) & (df["due"] > 0), "due"]
    assert dues.min() >= cap["floor"] - 1e-6 and dues.max() <= cap["cap"] + 1e-6, "floor/cap violated"
    assert abs(fx["unpaid_at_n30"]) < 1 and abs(flx["unpaid_at_n30"]) < 1, (fx, flx)
    assert abs(res["flex"][0]["paid_cum"].iloc[-1] - res["fixed"][0]["paid_cum"].iloc[-1]) < 1, "same total"
    assert flx["stress_days"] <= fx["stress_days"] // 2, (flx["stress_days"], fx["stress_days"])
    assert df["lag"].max() <= cap["k_rupees"] + 7 * cap["cap"], "deferral cap exceeded"
    print("fixed:", {k: fx[k] for k in ("stress_days", "squeeze_days", "bounces", "unpaid_at_n30")})
    print("flex: ", {k: flx[k] for k in ("stress_days", "squeeze_days", "bounces", "unpaid_at_n30")})
    print(f"flex NPV gap vs fixed: ₹{fx['npv_collections'] - flx['npv_collections']:,.0f}")
    strict = simulate(155_000, qr, other, opex, fc, policy="flex", hazard_mult=0, deferral_ok=lambda t, s: False)
    assert strict["lag"].max() <= 1.0, "without deferral, flex must never fall behind the fixed path"
    print("loan.py self-check passed")


if __name__ == "__main__":
    print_demo_numbers()
    _check()
