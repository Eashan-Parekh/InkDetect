#!/bin/bash
# Start InkDetect and open it in the browser. Press Control-C to stop.
cd "$(dirname "$0")" || exit 1
FIRST="${INKDETECT_PORT:-8765}"

# Use the first free port from the preferred one, and reuse InkDetect if it is already running there.
PORT=""
for p in $(seq "$FIRST" $((FIRST + 10))); do
  if curl -fs -m 2 "http://127.0.0.1:$p/api/health" 2>/dev/null | grep -q '"worker"'; then
    echo "InkDetect is already running at http://127.0.0.1:$p"
    [ -z "$INKDETECT_NO_BROWSER" ] && open "http://127.0.0.1:$p"
    exit 0
  fi
  if ! lsof -nP -iTCP:"$p" -sTCP:LISTEN >/dev/null 2>&1; then PORT="$p"; break; fi
  echo "Port $p is in use by another program. Trying the next one."
done
if [ -z "$PORT" ]; then
  echo "No free port was found. Choose one yourself, for example: INKDETECT_PORT=9100 ./start.sh"
  exit 1
fi
URL="http://127.0.0.1:$PORT"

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

DATA="${INKDETECT_DATA:-$PWD/var}"
mkdir -p "$DATA" && chmod 700 "$DATA" || { echo "The folder for stored work could not be created: $DATA"; exit 1; }
export INKDETECT_DATA="$(cd "$DATA" && pwd)"
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 DO_NOT_TRACK=1
(
  for _ in $(seq 1 80); do
    curl -fs -m 1 "$URL/api/health" >/dev/null 2>&1 && { echo "InkDetect is ready at $URL (Control-C to stop)"; [ -z "$INKDETECT_NO_BROWSER" ] && open "$URL"; exit 0; }
    sleep 0.25
  done
  echo "InkDetect did not start in time. See $INKDETECT_DATA/server.log"
) &
cd backend && exec ../.venv/bin/python -m uvicorn inkdetect.server:app --host 127.0.0.1 --port "$PORT" --log-level warning --no-access-log 2>> "$INKDETECT_DATA/server.log"
