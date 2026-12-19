#!/bin/bash
# Install everything InkDetect needs inside this folder. Safe to run again.
cd "$(dirname "$0")/.." || exit 1
set -e
command -v python3.13 >/dev/null || { echo "Python 3.13 is needed."; exit 1; }
command -v npm >/dev/null || { echo "Node.js is needed."; exit 1; }
[ -x .venv/bin/python ] || python3.13 -m venv .venv
.venv/bin/pip install -q --disable-pip-version-check -r requirements.lock
(cd frontend && npm ci --no-audit --no-fund && npm run build)
.venv/bin/python scripts/fetch_models.py
echo "Ready. Start InkDetect with ./start.sh"
