"""Cash-flow forecasts (§3): rolling-origin TimesFM 2.5 + baselines, and the metrics table.

Origins per merchant: 13 pre-loan (every 14 days, metrics) + 53 weekly during tenure (day 0..364).
Horizon 30. Stored quantiles: p10, p40, p50, p60, p90.

  .venv/bin/python forecast.py timesfm     # ~20 min on CPU → data/forecasts_timesfm.parquet
  .venv/bin/python forecast.py baseline    # seconds      → data/forecasts_baseline.parquet
  .venv/bin/python forecast.py metrics     # → reports/forecast_metrics.csv
"""
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

import config as C

DATA = Path(__file__).parent / "data"
REPORTS = Path(__file__).parent / "reports"
H = 30
CTX = 512
Q = ["p10", "p40", "p50", "p60", "p90"]
TFM_IDX = [1, 4, 5, 6, 9]          # TimesFM quantile head: index 0 = point, 1..9 = P10..P90
PRE_ORIGINS = [-14 * k for k in range(13, 0, -1)]
TENURE_ORIGINS = list(range(0, C.TENURE_DAYS, 7))


def origins(m):
    return [(r.merchant_id, r.origin_day + k, k) for r in m.itertuples()
            for k in PRE_ORIGINS + TENURE_ORIGINS]


def series(obs):
    return {mid: g["qr_inflow"].to_numpy(np.float32) for mid, g in obs.groupby("merchant_id", sort=False)}


def _frame(keys, arr):
    """keys: [(mid, origin, k)], arr: (n, H, 5) → long DataFrame."""
    n = len(keys)
    return pd.DataFrame({
        "merchant_id": np.repeat([k[0] for k in keys], H),
        "origin": np.repeat([k[1] for k in keys], H).astype("int32"),
        "loan_day": np.repeat([k[2] for k in keys], H).astype("int32"),   # origin relative to loan start
        "h": np.tile(np.arange(1, H + 1), n).astype("int16"),
        **{q: arr[:, :, i].reshape(-1).astype("float32") for i, q in enumerate(Q)},
    })


# --------------------------------------------------------------------------- baselines
def baseline_one(ctx, origin):
    """MA-28 × weekday profile; quantiles from the last 90 days' in-sample ratio residuals."""
    wd = (np.arange(origin - len(ctx), origin + H)) % 7
    hist, hwd = ctx[-84:], wd[:len(ctx)][-84:]
    mean = hist.mean() + 1e-6
    prof = np.array([hist[hwd == d].mean() / mean if (hwd == d).any() else 1.0 for d in range(7)])
    level = ctx[-28:].mean()
    cs = np.concatenate([[0.0], np.cumsum(ctx, dtype=np.float64)])
    i = np.arange(len(ctx) - 90, len(ctx))
    fitted = (cs[i] - cs[i - 28]) / 28 * prof[wd[:len(ctx)][-90:]]   # trailing MA-28 at each day
    ratio = ctx[-90:] / np.maximum(fitted, 1e-6)
    qs = np.quantile(ratio, [0.1, 0.4, 0.5, 0.6, 0.9])
    point = level * prof[wd[len(ctx):]]
    return point[:, None] * qs[None, :]


def run_baseline(m, obs):
    s = series(obs)
    keys = origins(m)
    arr = np.stack([baseline_one(s[mid][:o], o) for mid, o, _ in keys])
    df = _frame(keys, arr)
    df.to_parquet(DATA / "forecasts_baseline.parquet")
    return df


# --------------------------------------------------------------------------- TimesFM
def load_timesfm():
    import timesfm
    model = timesfm.TimesFM_2p5_200M_torch.from_pretrained("google/timesfm-2.5-200m-pytorch",
                                                           torch_compile=False)
    # CPU: MPS fails inside TimesFM (float64 padding), see §3.3 spike result.
    model.compile(timesfm.ForecastConfig(
        max_context=CTX, max_horizon=128, per_core_batch_size=128, normalize_inputs=True,
        use_continuous_quantile_head=True, force_flip_invariance=False, infer_is_positive=True,
        fix_quantile_crossing=True))
    return model


_worker_model = None


def worker_init():
    """Process-pool initializer (live.py): TimesFM lives in its own process, away from LightGBM."""
    global _worker_model
    _worker_model = load_timesfm()
    timesfm_forecast(_worker_model, [np.ones(64, np.float32)])     # warm up


def worker_forecast(contexts):
    return timesfm_forecast(_worker_model, contexts)


def timesfm_forecast(model, contexts, chunk=2048):
    out = []
    for i in range(0, len(contexts), chunk):
        _, quant = model.forecast(horizon=H, inputs=contexts[i:i + chunk])
        out.append(np.clip(quant[:, :H, TFM_IDX], 0, None))
    return np.concatenate(out)


def run_timesfm(m, obs):
    s = series(obs)
    keys = origins(m)
    model = load_timesfm()
    parts_dir = DATA / "forecasts_timesfm_parts"      # one file per chunk: a killed run resumes
    parts_dir.mkdir(exist_ok=True)
    parts, t0, chunk = [], time.time(), 8192
    for i in range(0, len(keys), chunk):
        ks = keys[i:i + chunk]
        part = parts_dir / f"{i:07d}_{len(ks)}.parquet"
        if not part.exists():
            arr = timesfm_forecast(model, [s[mid][max(0, o - CTX):o] for mid, o, _ in ks])
            _frame(ks, arr).to_parquet(part)
        parts.append(pd.read_parquet(part))
        done = i + len(ks)
        print(f"{done:,}/{len(keys):,} series, {time.time() - t0:.0f}s elapsed, "
              f"eta {(time.time() - t0) / done * (len(keys) - done) / 60:.1f} min", flush=True)
    df = pd.concat(parts, ignore_index=True)
    df.to_parquet(DATA / "forecasts_timesfm.parquet")
    for p in parts_dir.glob("*.parquet"):
        p.unlink()
    parts_dir.rmdir()
    return df


def refresh(ids, source="timesfm"):
    """Re-forecast only these merchants (e.g. hand-crafted demo merchants) and replace their rows."""
    m = pd.read_parquet(DATA / "merchants.parquet")
    obs = pd.read_parquet(DATA / "daily.parquet", columns=["merchant_id", "day", "qr_inflow"])
    m, obs = m[m.merchant_id.isin(ids)], obs[obs.merchant_id.isin(ids)]
    s, keys = series(obs), origins(m)
    if source == "timesfm":
        new = _frame(keys, timesfm_forecast(load_timesfm(), [s[mid][max(0, o - CTX):o] for mid, o, _ in keys]))
    else:
        new = _frame(keys, np.stack([baseline_one(s[mid][:o], o) for mid, o, _ in keys]))
    p = DATA / f"forecasts_{source}.parquet"
    old = pd.read_parquet(p)
    pd.concat([old[~old.merchant_id.isin(ids)], new], ignore_index=True).to_parquet(p)
    return new


# --------------------------------------------------------------------------- lookups
def load(source="timesfm"):
    p = DATA / f"forecasts_{source}.parquet"
    if source == "timesfm" and not p.exists():
        p = DATA / "forecasts_baseline.parquet"
    return pd.read_parquet(p)


def index(fc):
    """{(merchant_id, loan_day): (H, 5) array} for fast ledger lookups."""
    arr = fc[Q].to_numpy().reshape(-1, H, len(Q))
    keys = fc[["merchant_id", "loan_day"]].iloc[::H].itertuples(index=False, name=None)
    return dict(zip(keys, arr))


def ledger_forecaster(fx, mid, qr_obs_tenure):
    """forecast_fn for loan.simulate: P40 from the weekly origin; scaled if the lender's observed QR
    (after any dodge) fell below what the forecast was made on."""
    def fc(t, h, seen):
        k = min(t - t % 7, TENURE_ORIGINS[-1])
        p40 = fx[(mid, k)][t - k:t - k + h, 1]
        if t >= 14:
            ratio = np.mean(seen[-14:]) / max(np.mean(qr_obs_tenure[t - 14:t]), 1.0)
            p40 = p40 * min(ratio, 1.0)
        return p40
    return fc


# --------------------------------------------------------------------------- metrics
def pinball(y, q, tau):
    d = y - q
    return np.maximum(tau * d, (tau - 1) * d)


def metrics(m, obs):
    s = series(obs)
    rows = []
    srcs = {k: pd.read_parquet(DATA / f"forecasts_{k}.parquet") for k in ("timesfm", "baseline")
            if (DATA / f"forecasts_{k}.parquet").exists()}
    arch = m.set_index("merchant_id")["h_archetype"]
    for name, fc in srcs.items():
        pre = fc[fc["loan_day"] < 0]
        y = np.array([s[mid][o + h - 1] for mid, o, h in pre[["merchant_id", "origin", "h"]].itertuples(
            index=False, name=None)])
        pre = pre.assign(y=y, archetype=pre["merchant_id"].map(arch))
        for a, g in [("all", pre)] + list(pre.groupby("archetype")):
            rows.append({
                "model": name, "archetype": a, "n": len(g),
                "wape_p50": np.abs(g.y - g.p50).sum() / g.y.sum(),
                **{f"pinball_{q}": pinball(g.y, g[q], int(q[1:]) / 100).mean() / g.y.mean() for q in Q},
                "coverage_p10_p90": ((g.y >= g.p10) & (g.y <= g.p90)).mean(),
                "exceed_p40": (g.y >= g.p40).mean(),
            })
    # point-only baselines
    for name, f in {"seasonal_naive": lambda x, o, h: x[o + h - 1 - 364],
                    "ma90": lambda x, o, h: x[o - 90:o].mean()}.items():
        k = srcs.get("baseline", next(iter(srcs.values())))
        pre = k[k["loan_day"] < 0]
        ys, ps = [], []
        for mid, o, h in pre[["merchant_id", "origin", "h"]].itertuples(index=False, name=None):
            x = s[mid]
            ys.append(x[o + h - 1])
            ps.append(f(x, o, h) if o + h - 1 - 364 >= 0 or name == "ma90" else x[o - 7 + (h - 1) % 7])
        ys, ps = np.array(ys), np.array(ps)
        rows.append({"model": name, "archetype": "all", "n": len(ys), "wape_p50": np.abs(ys - ps).sum() / ys.sum()})
    out = pd.DataFrame(rows)
    REPORTS.mkdir(exist_ok=True)
    out.to_csv(REPORTS / "forecast_metrics.csv", index=False)
    return out


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "baseline"
    m = pd.read_parquet(DATA / "merchants.parquet")
    obs = pd.read_parquet(DATA / "daily.parquet", columns=["merchant_id", "day", "qr_inflow"])
    if cmd == "timesfm":
        run_timesfm(m, obs)
    elif cmd == "baseline":
        df = run_baseline(m, obs)
        print(f"baseline: {len(df):,} rows")
    elif cmd == "refresh":                       # forecast.py refresh R_base R_seasonal ...
        for src in ("baseline", "timesfm"):
            refresh(sys.argv[2:], src)
        print("refreshed", sys.argv[2:])
    elif cmd == "metrics":
        print(metrics(m, obs).round(3).to_string())
