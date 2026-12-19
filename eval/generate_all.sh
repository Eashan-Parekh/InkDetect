#!/bin/bash
# One model at a time, to keep memory low. Safe to stop and restart.
cd "$(dirname "$0")/.." || exit 1
for m in phi4-mini qwen3-vl llama3.2; do .venv/bin/python eval/generate.py $m; done
for m in phi4-mini qwen3-vl llama3.2; do .venv/bin/python eval/generate.py $m --only paraphrase; done
