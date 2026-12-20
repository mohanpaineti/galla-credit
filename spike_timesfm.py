"""Hour-1 spike: does TimesFM 2.5 run on the M4 GPU (MPS), how fast, and do outputs match CPU?

Run: .venv/bin/python spike_timesfm.py
"""
import os
import time

os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")

import numpy as np
import torch
import timesfm

HORIZON = 30
N_SERIES = 128
CONTEXT = 365


def fake_series(n, length, seed=0):
    """Kirana-like daily sales: weekday pattern, noise, a few zero days."""
    rng = np.random.default_rng(seed)
    t = np.arange(length)
    out = []
    for _ in range(n):
        base = rng.lognormal(np.log(3000), 0.5)
        weekly = 1 + 0.3 * np.sin(2 * np.pi * t / 7 + rng.uniform(0, 6))
        yearly = 1 + 0.2 * np.sin(2 * np.pi * t / 365 + rng.uniform(0, 6))
        y = base * weekly * yearly * rng.lognormal(0, 0.25, length)
        y[rng.random(length) < 0.03] = 0.0
        out.append(y.astype(np.float32))
    return out


def load(device):
    m = timesfm.TimesFM_2p5_200M_torch.from_pretrained(
        "google/timesfm-2.5-200m-pytorch", torch_compile=False)
    if device == "mps":
        # TimesFM only picks CUDA or CPU; inputs follow self.model.device, outputs come back via .cpu().
        m.model.device = torch.device("mps")
        m.model.to("mps")
    m.compile(timesfm.ForecastConfig(
        max_context=512, max_horizon=128, per_core_batch_size=128,
        normalize_inputs=True, use_continuous_quantile_head=True,
        force_flip_invariance=False, infer_is_positive=True, fix_quantile_crossing=True))
    return m


def run(device, series):
    m = load(device)
    m.forecast(horizon=HORIZON, inputs=series[:4])  # warm-up
    t0 = time.perf_counter()
    point, quant = m.forecast(horizon=HORIZON, inputs=series)
    dt = time.perf_counter() - t0
    return point, quant, dt


if __name__ == "__main__":
    series = fake_series(N_SERIES, CONTEXT)
    results = {}
    devices = ["cpu"] + (["mps"] if torch.backends.mps.is_available() else [])
    for dev in devices:
        try:
            point, quant, dt = run(dev, series)
        except (TypeError, RuntimeError) as e:  # MPS: TimesFM pads inputs as float64, which MPS can't hold
            print(f"[{dev}] failed: {str(e).splitlines()[0]}")
            continue
        results[dev] = (point, quant, dt)
        print(f"[{dev}] point {point.shape} quant {quant.shape} "
              f"{dt:.2f}s for {N_SERIES} series = {dt / N_SERIES * 1000:.1f} ms/series")

    point, quant, _ = results["cpu"]
    assert quant.shape == (N_SERIES, HORIZON, 10), quant.shape
    assert np.allclose(point, quant[..., 5]), "point should equal the median (index 5)"
    assert (np.diff(quant[..., 1:], axis=-1) >= -1e-3).all(), "quantiles must not cross"
    print("P10/P40/P50/P90 day 1, series 0:", quant[0, 0, [1, 4, 5, 9]].round(0))

    best = min(results, key=lambda d: results[d][2])
    print(f"est. full rolling job ({2000 * 65} series) on {best}: "
          f"{results[best][2] / N_SERIES * 2000 * 65 / 60:.0f} min")
    if "mps" in results:
        diff = np.abs(results["mps"][1] - quant).max()
        rel = diff / (np.abs(quant).max() + 1e-9)
        print(f"max |mps - cpu| = {diff:.3f} (relative {rel:.2e})")
        best = min(results, key=lambda d: results[d][2])
        print("faster device:", best)
        total = 2000 * 65
        print(f"est. full rolling job ({total} series) on {best}: "
              f"{results[best][2] / N_SERIES * total / 3600:.2f} h")
