#!/bin/bash
# Install everything InkDetect needs inside this folder. Safe to run again.
cd "$(dirname "$0")/.." || exit 1
set -e
stop() { echo "$1"; exit 1; }
[ "$(uname -s)" = Darwin ] && [ "$(uname -m)" = arm64 ] || stop "InkDetect needs a Mac with Apple silicon."
command -v python3.13 >/dev/null || stop "Python 3.13 is needed. Install it from python.org, then run this again."
command -v npm >/dev/null || stop "Node.js is needed. Install it from nodejs.org, then run this again."
free=$(df -g . | awk 'NR==2 {print $4}')
[ -x .venv/bin/python ] || [ "$free" -ge 25 ] || echo "Note: only $free GB is free. Models are not downloaded if less than 20 GB would remain."

# Downloads are cached here, so nothing outside this folder changes.
export PIP_CACHE_DIR="$PWD/.cache/pip" npm_config_cache="$PWD/.cache/npm" HF_HOME="$PWD/.cache/hf" HF_HUB_DISABLE_TELEMETRY=1

echo "1 of 3: Python packages"
[ -x .venv/bin/python ] || python3.13 -m venv .venv
.venv/bin/pip install -q --no-cache-dir --disable-pip-version-check -r requirements.lock
echo "2 of 3: interface"
(cd frontend && npm ci --no-audit --no-fund --silent && npm run build --silent)
echo "3 of 3: models (about 2.6 GB)"
.venv/bin/python scripts/fetch_models.py
for m in desklib paddleocr-vl bge-small; do
  [ -f "models/$m/model.safetensors" ] || stop "The model '$m' could not be installed. Free some space or check the connection, then run this again."
done
echo "Ready. Start InkDetect with ./start.sh"
