#!/bin/bash
# Start InkDetect and open it in the browser. Press Control-C to stop.
cd "$(dirname "$0")" || exit 1
PORT="${INKDETECT_PORT:-8765}"
URL="http://127.0.0.1:$PORT"

if curl -fs -m 2 "$URL/api/health" 2>/dev/null | grep -q '"worker"'; then
  echo "InkDetect is already running at $URL"
  [ -z "$INKDETECT_NO_BROWSER" ] && open "$URL"
  exit 0
fi
if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "Another program is using port $PORT. Start InkDetect on a different port, for example:"
  echo "  INKDETECT_PORT=8770 ./start.sh"
  exit 1
fi
if [ ! -x .venv/bin/python ]; then
  echo "InkDetect is not installed yet. Run: ./scripts/setup.sh"
  exit 1
fi
if [ ! -f frontend/dist/index.html ]; then
  echo "Building the interface (first start only)..."
  (cd frontend && npm ci --no-audit --no-fund --silent && npm run build --silent) || { echo "The interface could not be built."; exit 1; }
fi
for m in desklib paddleocr-vl bge-small; do
  [ -f "models/$m/model.safetensors" ] || echo "Note: the model '$m' is missing. Run: .venv/bin/python scripts/fetch_models.py $m"
done

mkdir -p var && chmod 700 var
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 DO_NOT_TRACK=1
(
  for _ in $(seq 1 80); do
    curl -fs -m 1 "$URL/api/health" >/dev/null 2>&1 && { echo "InkDetect is ready at $URL (Control-C to stop)"; [ -z "$INKDETECT_NO_BROWSER" ] && open "$URL"; exit 0; }
    sleep 0.25
  done
  echo "InkDetect did not start in time. See var/server.log"
) &
cd backend && exec ../.venv/bin/python -m uvicorn inkdetect.server:app --host 127.0.0.1 --port "$PORT" --log-level warning --no-access-log 2>> ../var/server.log
