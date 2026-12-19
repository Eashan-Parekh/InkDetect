"""How much do poor photos cost? The same eight development pages, damaged in six ways.

  python eval/degrade_check.py

Regions the dataset marks as unreadable are not skipped here, because their
positions move with the damage. The undamaged row is scored the same way, so the
rows can be compared with each other but not with the main table.
"""
import json, pathlib, sys
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "eval")]
import ocr_merge as M
KINDS = ["", "sideways", "rotate", "perspective", "shadow", "blur", "noise"]

def main():
    index = M.page_index("dev"); M.gnhk.ignore_regions = lambda tokens: []; out = {}
    first = M.BASE / "dev" / "paddleocr-vl-orient+perspective+deskew-blur"
    ids = sorted(f.stem for f in first.glob("*.json"))
    for kind in KINDS:
        M.STEPS = f"orient+perspective+deskew-{kind}" if kind else "perspective+deskew"
        folders = [M.BASE / "dev" / f"{n}-{M.STEPS}" for n in ("vision", "vision-lc", "paddleocr-vl")]
        have = [i for i in ids if all((f / f"{i}.json").exists() for f in folders)]
        if not have: print(kind or "undamaged", "not run yet"); continue
        E, N, bad, marked, good, good_marked = [], [], 0, 0, 0, 0
        for i in have:
            words, _ = M.merged("dev", i, index[i]); truth = " ".join(index[i]["truth"])
            e, n = M.cer(truth, " ".join(w.t for w in words)); E.append(e); N.append(n)
            wrong, _, _ = M.label(words, truth.split())
            bad += sum(wrong); marked += sum(b and w.u for b, w in zip(wrong, words)); good += len(words) - sum(wrong); good_marked += sum(not b and w.u for b, w in zip(wrong, words))
        row = dict(pages=len(have), cer=[round(float(x) * 100, 1) for x in M.boot(E, N)], errors_marked=round(100 * marked / max(1, bad), 1), correct_marked=round(100 * good_marked / max(1, good), 1))
        out[kind or "undamaged"] = row; print(f"{kind or 'undamaged':12s}", row)
    (ROOT / "eval/results/damaged_photos.json").write_text(json.dumps(out, indent=1))

if __name__ == "__main__": main()
