#!/bin/bash
# Test InkDetect.   ./scripts/test.sh         fast: about half a minute, no models needed
#                   ./scripts/test.sh full    everything, with the real models: several minutes, needs the GPU to itself
cd "$(dirname "$0")/.." || exit 1
export PLAYWRIGHT_BROWSERS_PATH="$PWD/.browsers" npm_config_cache="$PWD/.cache/npm" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
LOGS=$(mktemp -d); trap 'rm -rf "$LOGS"' EXIT
T=tests/backend; names=(); pids=()
part() { local name="$1"; shift; "$@" > "$LOGS/$name" 2>&1 & names+=("$name"); pids+=($!); }
finish() { # wait for every part, and show the output of those that failed
  for i in "${!pids[@]}"; do
    if wait "${pids[$i]}"; then echo "passed  ${names[$i]}: $(grep -E ' passed|Tests  ' "$LOGS/${names[$i]}" | tail -1 | tr -s ' =')"
    else FAILED=1; echo "FAILED  ${names[$i]}"; tail -60 "$LOGS/${names[$i]}"; fi
  done
  names=(); pids=()
}
in_frontend() { cd frontend && "$@"; }

FAILED=0
part text-and-states .venv/bin/python -m pytest -q -rs $T/test_text_tools.py $T/test_states.py $T/test_pdf.py $T/test_security.py
part lifecycle .venv/bin/python -m pytest -q -rs $T/test_lifecycle.py $T/test_uploads.py
part processes .venv/bin/python -m pytest -q -rs $T/test_processes.py
part types in_frontend npx tsc --noEmit
part interface-logic in_frontend npx vitest run
finish
if [ "$1" = full ]; then
  (cd frontend && npm run build --silent >/dev/null) || { echo "FAILED  build"; exit 1; }
  part browser-1 in_frontend npx playwright test everywhere
  part browser-2 in_frontend env DEMO_PORT=8796 npx playwright test app report text z-delete
  finish
  # One at a time from here, because only one large model may be loaded.
  part real-models .venv/bin/python -m pytest -q -rs -m models; finish
  part real-models-in-browser in_frontend env LIVE=1 npx playwright test; finish
fi
[ $FAILED = 0 ] && echo "All parts passed." || { echo "Something failed."; exit 1; }
