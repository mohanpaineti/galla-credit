#!/usr/bin/env bash
# Rebuild every output the dashboard reads, in dependency order.
#   ./run_all.sh          fast (~10 min): reuse data/ and forecasts; backtest → sweep → risk → studies → export
#   ./run_all.sh --full   from scratch (~35 min): also regenerate the synthetic world and all forecasts (TimesFM ~20 min)
# Then restart the API (uvicorn api:app --port 8000) so the live encore picks up the new risk model.
set -euo pipefail
cd "$(dirname "$0")"
PY=.venv/bin/python
step() { echo; echo "== $1 ($(date +%H:%M:%S))"; }

if [[ "${1:-}" == "--full" ]]; then
  step "synthetic world";  $PY data_gen.py
  step "baseline forecasts"; $PY forecast.py baseline
  step "TimesFM forecasts (resumable)"; $PY forecast.py timesfm
  step "forecast metrics"; $PY forecast.py metrics
fi
step "backtest";          $PY backtest.py timesfm
step "holdback sweep";    $PY backtest.py sweep
step "risk model";        $PY risk.py timesfm
step "evidence studies";  $PY studies.py all
step "export API JSON";   $PY export.py timesfm
step "offline backup data + frontend build"   # client.ts falls back to frontend/src/mock if the API is down
for f in applications merchants portfolio ramesh_base ramesh_seasonal ramesh_decline ramesh_switch ramesh_switch_aa; do
  cp "data/api/$f.json" "frontend/src/mock/$f.json"
done
rm -rf frontend/public/data && cp -R data/api frontend/public/data   # committed snapshot: Vercel builds the static demo from it
(cd frontend && npm run build >/dev/null) && echo "frontend built"
step "self-checks";       $PY loan.py >/dev/null && echo "loan.py ok"
echo; echo "done $(date +%H:%M:%S)"
