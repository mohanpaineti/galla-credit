"""FastAPI backend: serves precomputed JSON bundles + the built frontend.

Run: .venv/bin/uvicorn api:app --port 8000
"""
import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).parent
# export.py writes data/api/; until then serve the mock contract files.
SRC = ROOT / "data" / "api" if (ROOT / "data" / "api").exists() else ROOT / "frontend" / "src" / "mock"
SCENARIOS = {"base", "seasonal", "decline", "switch", "switch_aa"}
decisions: dict[str, str] = {}  # demo only, in memory

app = FastAPI(title="Galla Credit")


def load(name):
    p = SRC / f"{name}.json"
    if not p.exists():
        raise HTTPException(404, f"{name} not found")
    return json.loads(p.read_text())


@app.get("/api/applications")
def applications():
    return load("applications")


@app.get("/api/merchants")
def merchants():
    return load("merchants")


@app.get("/api/queue")
def queue():
    return sorted((m for m in load("merchants") if m["band"] != "Low"), key=lambda m: -m["score"])


@app.get("/api/merchants/{mid}")
def merchant(mid: str, scenario: str = "base"):
    if scenario not in SCENARIOS:
        raise HTTPException(400, f"scenario must be one of {sorted(SCENARIOS)}")
    if mid == "M0000":                     # demo merchant: five scripted futures
        return load(f"ramesh_{scenario}")
    return load(f"merchant_{mid}")         # export.py writes a bundle for every queue row; else 404


@app.post("/api/merchants/{mid}/aa-consent")
def aa_consent(mid: str):
    return load("ramesh_switch_aa")


_live = None


def live():
    """Live encore engine (live.py), created once; its TimesFM worker starts loading immediately."""
    global _live
    if _live is None:
        import live as L
        _live = L.Live()
    return _live


@app.on_event("startup")
def warm_live():
    try:
        live()
    except Exception as e:                 # precomputed bundles still serve; the UI falls back on 503
        print("live encore unavailable:", e)


@app.post("/api/merchants/{mid}/simulate")
def simulate(mid: str, body: dict):
    if mid != "M0000":
        raise HTTPException(404, "live runs exist for the demo merchant only")
    try:
        b = live().run(float(body.get("dropPct", 40)), float(body.get("paytmShareDropPct", 0)),
                       int(body.get("startDay", 120)))
    except Exception as e:
        raise HTTPException(503, f"live run failed: {e}")
    return Response(json.dumps(b, default=lambda v: v.item()), media_type="application/json")


@app.post("/api/merchants/{mid}/decision")
def decision(mid: str, body: dict):
    action = body.get("action")
    if action not in ("approve", "reject", "review"):
        raise HTTPException(400, "action must be approve | reject | review")
    decisions[mid] = action
    return {"id": mid, "action": action}


@app.get("/api/portfolio")
def portfolio():
    return load("portfolio")


if (ROOT / "frontend" / "dist").exists():
    app.mount("/", StaticFiles(directory=ROOT / "frontend" / "dist", html=True), name="frontend")
