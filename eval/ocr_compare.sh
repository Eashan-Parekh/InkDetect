#!/bin/bash
# Run several OCR configurations at once. Usage: ocr_compare.sh <split> "<args>" "<args>" ...
cd "$(dirname "$0")/.." || exit 1
split=$1; shift
for a in "$@"; do .venv/bin/python eval/ocr_run.py --split "$split" $a & done
wait
