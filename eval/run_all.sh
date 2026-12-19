#!/bin/bash
# Repeat the whole evaluation: ./eval/run_all.sh
# Takes several hours, one large model at a time. Finished steps are kept in eval/work, so it can be
# stopped and started again. Delete eval/work to start from nothing. Seeds and samples are fixed in the scripts.
# Needs the evaluation data (scripts/fetch_gnhk.py, eval/essays.py) and the two extra writing models
# (scripts/fetch_models.py phi4-mini qwen3-vl), plus llama3.2:3b in Ollama.
cd "$(dirname "$0")/.." || exit 1
PY=.venv/bin/python
S=perspective+deskew
set -e
step() { echo "== $1"; shift; "$@"; }

step "Detector matches its publisher's example" $PY eval/detector_check.py
for split in dev test; do
  step "Reading $split handwriting" $PY eval/ocr_run.py --split $split --engine vision --steps $S
  $PY eval/ocr_run.py --split $split --engine vision --steps $S --correction 1
  if [ $split = dev ]; then only="--legible 1"; else only=""; fi
  $PY eval/ocr_run.py --split $split --engine paddleocr-vl --steps $S $only
  $PY eval/ocr_merge.py score $split
  step "Reading $split printed pages" $PY eval/render.py run $split all
  $PY eval/render.py score $split
done
for d in sideways rotate perspective shadow blur noise; do
  for args in "--engine vision" "--engine vision --correction 1" "--engine paddleocr-vl"; do
    $PY eval/ocr_run.py --split dev --steps orient+$S --legible 1 --limit 8 --degrade $d $args
  done
done
step "Damaged photos" $PY eval/degrade_check.py
$PY eval/ocr_confusions.py

for m in phi4-mini qwen3-vl llama3.2; do step "Essays by $m" $PY eval/generate.py $m; done
step "Essays rewritten by another model" $PY eval/generate.py phi4-mini --only paraphrase
step "Scoring student essays" $PY eval/detector_score.py human --lengths 100,250,400,150
$PY eval/detector_score.py human --lengths 50 --limit 1600
$PY eval/detector_score.py human --condition spell,read5,read15 --lengths 250,100 --limit 1600
step "Scoring AI essays" $PY eval/detector_score.py ai --lengths 100,250,400,150,50
$PY eval/detector_score.py ai --condition light,mixed,spell,read5,read15 --lengths 250,100 --model qwen3-vl
$PY eval/detector_score.py extra --lengths 100,150,0
step "Limits and held-out results" $PY eval/detector_report.py   # add --write to change the limits in the app
$PY eval/detector_baseline.py
$PY eval/detection_tables.py > eval/results/detection_tables.md
$PY eval/ocr_essays.py read
$PY eval/ocr_essays.py compare

for kind in exact12 exact30 light ocr none; do
  step "Similarity: $kind" $PY eval/similarity_eval.py --split test --cases 80 --kinds $kind | tee eval/results/similarity_test_$kind.txt
done
$PY eval/summarise_similarity.py
step "Similar meaning" $PY eval/meaning_eval.py test
echo "Results are in eval/results."
