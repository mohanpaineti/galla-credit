"""Live encore (§8): re-run the whole chain for Ramesh with a custom shock, in seconds.

generate (data_gen) → TimesFM forecasts (66 series) → ledgers (backtest) → risk score (risk) → bundle (export).
Live() starts a TimesFM worker process once (warm at API start); Live.run() is the per-request path.
TimesFM runs in its own process: torch and LightGBM each bring an OpenMP runtime, and on macOS the two in one
process segfault or deadlock.
"""
import multiprocessing as mp
from types import SimpleNamespace

import lightgbm as lgb
import numpy as np
import pandas as pd

import backtest as B
import config as C
import data_gen as G
import export as E
import forecast as F
import risk as R

MID = "R_custom"


class Live:
    def __init__(self):
        self.pool = mp.get_context("spawn").Pool(1, initializer=F.worker_init)
        self.booster = lgb.Booster(model_file=str(E.ROOT / "models" / "risk.txt"))
        self.ref = np.load(E.ROOT / "models" / "risk_reference.npy")
        _, ob, _ = G.ramesh("base")                       # same base scaling as data_gen.ramesh_all
        self.base = 5200.0 * 2800 / ob["qr_inflow"].iloc[G.RAMESH_ORIGIN - 90:G.RAMESH_ORIGIN].mean()

    def run(self, drop_pct=40, share_drop_pct=0, start_day=120):
        drop, share = np.clip(drop_pct, 0, 80) / 100, np.clip(share_drop_pct, 0, 80) / 100
        start = int(np.clip(start_day, 30, 300))

        def shock_fn(shock, paytm, origin, monsoon):           # usual (deep) monsoon + the custom shock
            if drop:
                shock = shock * G.ramp(len(shock), origin + start, 30, drop)
            if share:
                paytm = paytm * G.ramp(len(paytm), origin + start, 10, share)
            return shock, paytm

        s, ob, h = G.ramesh("custom", self.base, id=MID, shock_fn=shock_fn,
                            static={"active_daily_loans": 0, "inquiries_30d": 0, "bureau_obligations": 0.0,
                                    "name": "Ramesh Kirana Store", "h_shock_day": G.RAMESH_ORIGIN + start})
        m = pd.DataFrame([s])
        qr = ob.qr_inflow.to_numpy(np.float32)
        keys = F.origins(m)
        arr = self.pool.apply(F.worker_forecast, ([qr[max(0, o - F.CTX):o] for _, o, _ in keys],))
        fx = F.index(F._frame(keys, arr))
        row = next(m.itertuples())
        uw, rows, ledgers = B.run_merchant(row, ob, h, fx, hazards=(1.0,))
        led = pd.concat(ledgers, ignore_index=True)
        flex = led[led.arm == R.ARM]
        principal = next(r["principal"] for r in rows if r["arm"] == R.ARM)
        scored = R.score(R.features(m.iloc[0], ob, h, flex, fx, principal), self.booster, self.ref)
        w = SimpleNamespace(m=m.set_index("merchant_id", drop=False), og=ob.groupby("merchant_id"),
                            hg=h.groupby("merchant_id"), lg=led.groupby(["merchant_id", "arm"]),
                            rg=scored.groupby("merchant_id"), fx=fx, booster=self.booster,
                            uw=pd.DataFrame([{"merchant_id": MID, **uw}]).set_index("merchant_id"))
        label = f"Custom: sales −{drop_pct:.0f}%, Paytm share −{share_drop_pct:.0f}% from day {start}"
        return E.bundle(w, MID, "custom", label, start, C.DEMO_MERCHANT)


def _check():
    import json
    import time
    lv = Live()
    t0 = time.time()
    b = lv.run(45, 0, 40)
    print(f"live run {time.time() - t0:.1f}s (incl. TimesFM load); limit {b['limit']['limit']}; alerts",
          [(a["t"], a["kind"]) for a in b["alerts"]["galla"]])
    assert b["limit"]["limit"] == 155_000 and any(a["kind"] == "high" for a in b["alerts"]["galla"]), b["alerts"]
    t0 = time.time()
    lv.run(0, 45, 120)
    print(f"warm run {time.time() - t0:.1f}s")
    json.dumps(b, default=lambda v: v.item())
    print("live.py self-check passed")


if __name__ == "__main__":
    # Run the check from a -c entry point: spawn re-imports a script __main__ (with LightGBM) in the worker.
    import subprocess
    import sys
    subprocess.run([sys.executable, "-c", "import live; live._check()"], check=True)
