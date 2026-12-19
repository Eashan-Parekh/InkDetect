"""How often the app thinks words are missing from a page, and how often they really are.

  python eval/missing_check.py dev|test      # uses the stored readings; a few seconds
"""
import json, pathlib, sys
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "eval")]
import ocr_merge as M
from ocr_score import page_index
from inkdetect.ocr import pipeline
from inkdetect.ocr.textmetrics import loose

def main(split):
    index = page_index(split); rows = []
    for page in M.pages_for(split, index, legible=True):
        out, info = M.merged(split, page["id"], page); gaps = pipeline.possibly_missing(info.get("first_only", []))
        truth = [loose(w) for line in page["truth"] for w in line.split()]; shown = [loose(w.t) for w in out]
        left = {w: truth.count(w) - shown.count(w) for w in set(truth)}; lost = [w for g in gaps for w in g["t"].split()]
        real = sum(left.get(loose(w), 0) > 0 for w in lost); skipped = sum(v for w, v in left.items() if w and v > 0)
        rows.append((len(gaps), len(lost), real, len(out), len(truth), skipped))
    r = np.array(rows); long = r[r[:, 3] >= 100]; share = long[:, 1] / (long[:, 1] + long[:, 3])
    print(json.dumps({"pages": len(r), "pages_with_a_gap": round(float((r[:, 0] > 0).mean()), 3), "gap_words_really_missing": round(float(r[:, 2].sum() / max(1, r[:, 1].sum())), 3), "words_in_gaps": int(r[:, 1].sum()), "skipped_words": int(r[:, 5].sum()), "skipped_words_in_a_gap": round(float(r[:, 2].sum() / max(1, r[:, 5].sum())), 3), "pages_of_100_words": len(long), "of_those_over_5%_in_gaps": int((share > .05).sum())}, indent=1))

if __name__ == "__main__": main(sys.argv[1])
