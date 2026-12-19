"""Score the two-reader result and fit the model that marks words as uncertain.

  python eval/ocr_merge.py fit            # development pages only; writes uncertainty.json
  python eval/ocr_merge.py score dev|test [--out file.json]

A shown word counts as wrong when, after aligning with the reference, it is not
the same word (case and edge punctuation ignored). Words missing from the output
cannot carry a mark, so they are reported separately.
"""
import argparse, json, pathlib, sys
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "eval")]
import gnhk
from ocr_score import bag, boot, inside, page_index
from inkdetect.ocr import merge, pipeline, vision
from inkdetect.ocr.textmetrics import align, cer, loose, normalise, wer
from inkdetect.ocr.vlm import VlmWord, tidy
BASE = ROOT / "eval/work/ocr"
STEPS = "perspective+deskew"

def lines(rec):
    return [vision.Line(l["text"], tuple(l["box"]), l["conf"], [vision.Word(w["t"], tuple(w["b"])) for w in l["words"]]) for r in rec["rows"] for l in r]

def load(split, pid, second=True):
    fixed, raw = (json.loads((BASE / split / f"{n}-{STEPS}" / f"{pid}.json").read_text()) for n in ("vision-lc", "vision"))
    words = None
    if second:
        rec = json.loads((BASE / split / f"paddleocr-vl-{STEPS}" / f"{pid}.json").read_text()); words = [VlmWord(tidy(w[0]), *w[1:]) for w in rec["vlm"] if tidy(w[0])] or None
    return pipeline.primary_words(lines(fixed), lines(raw)), words, fixed

def merged(split, pid, page, second=True, weights=None, threshold=None):
    first, words, rec = load(split, pid, second)
    original = {tuple(w["b"]): w["o"] for r in rec["rows"] for l in r for w in l["words"]}
    out, info = merge.combine(first, words, rec["sharpness"], weights, threshold)
    for w in out: w.b = original.get(tuple(w.b)) if w.b else None
    pipeline._fill_boxes(out)
    regions = gnhk.ignore_regions(page["tokens"])
    return [w for w in out if not (w.b and regions and any(inside(w.b, p, rec["source_size"]) for p in regions))], info

def label(out, truth_words):
    """1 = wrong, for every shown word; plus the truth word each one stands for."""
    wrong, target = [0] * len(out), [None] * len(out); missing = 0
    for i, j in align([w.t for w in out], truth_words):
        if i is None: missing += bool(loose(truth_words[j])); continue
        if j is not None: target[i] = truth_words[j]
        wrong[i] = int(bool(loose(out[i].t) or j is not None) and (j is None or loose(out[i].t) != loose(truth_words[j])))
    return wrong, target, missing

def prose(page):
    """Continuous writing rather than lists, tables or forms. Fixed on 2026-12-18, before the held-out run."""
    counts = [len(l.split()) for l in page["truth"]]
    return sum(counts) >= 60 and float(np.median(counts)) >= 5

def pages_for(split, index, second=True, legible=None, only_prose=False):
    have = set.intersection(*[{f.stem for f in (BASE / split / f"{n}-{STEPS}").glob("*.json")} for n in (["vision", "vision-lc"] + (["paddleocr-vl"] if second else []))])
    return [p for k, p in sorted(index.items()) if k in have and p["truth"] and (legible is None or p["legible"] == legible) and (not only_prose or prose(p))]

ZERO = {k: 0.0 for k in merge.FEATURES}

def fit():
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import GroupKFold
    index = page_index("dev"); fitted = {"version": "uncertainty-1", "weights": {}, "threshold": {}, "fitted_on": {}}
    for kind, second in (("two", True), ("one", False)):
        X, y, g = [], [], []
        for n, p in enumerate(pages_for("dev", index, second)[:260]):
            out, _ = merged("dev", p["id"], p, second, ZERO, 1.0)
            wrong, _, _ = label(out, " ".join(p["truth"]).split())
            for w, bad in zip(out, wrong): X.append([w.f[k] for k in merge.FEATURES]); y.append(bad); g.append(n)
        X, y, g = np.array(X, float), np.array(y), np.array(g)
        new = lambda: LogisticRegression(C=1.0, fit_intercept=False, max_iter=2000)
        held = np.zeros(len(y))
        for a, b in GroupKFold(5).split(X, y, g): held[b] = new().fit(X[a], y[a]).predict_proba(X[b])[:, 1]
        # Mark enough words to catch 85% of errors in cross-validation, leaving room for the 80% gate.
        t = float(np.quantile(held[y == 1], 0.15)); m = new().fit(X, y)
        from sklearn.metrics import roc_auc_score
        fitted["weights"][kind] = dict(zip(merge.FEATURES, map(float, m.coef_[0].round(4)))); fitted["threshold"][kind] = round(t, 4)
        fitted["fitted_on"][kind] = {"pages": int(g.max() + 1), "words": len(y), "errors": int(y.sum()), "cv_auc": round(float(roc_auc_score(y, held)), 3), "cv_errors_marked": round(float((held[y == 1] >= t).mean()), 3), "cv_correct_marked": round(float((held[y == 0] >= t).mean()), 3)}
        print(kind, fitted["fitted_on"][kind], "threshold", round(t, 3))
        print("  tradeoff: " + "  ".join(f"{int(q*100)}%->{(held[y==0] >= np.quantile(held[y==1], 1-q)).mean()*100:.0f}%" for q in (.6, .7, .75, .8, .85, .9, .95)))
        print("  ", fitted["weights"][kind])
    (ROOT / "backend/inkdetect/ocr/uncertainty.json").write_text(json.dumps(fitted, indent=1))

def score(split, second=True, legible=None, only_prose=False):
    index = page_index(split); R = []; changed = dict(unknown=0, exact=0, silent=0, silent_marked=0, silent_other_kept=0)
    for p in pages_for(split, index, second, legible, only_prose):
        out, info = merged(split, p["id"], p, second); truth = " ".join(p["truth"]); guess = " ".join(w.t for w in out)
        wrong, target, missing = label(out, truth.split()); e, n = cer(truth, guess); we, wn = wer(truth, guess); hit, tn, gn = bag(truth, guess)
        R.append(dict(id=p["id"], e=e, n=n, we=we, wn=wn, hit=hit, tn=tn, gn=gn, bad=sum(wrong), bad_marked=sum(b and w.u for b, w in zip(wrong, out)), good=len(out) - sum(wrong), good_marked=sum(not b and w.u for b, w in zip(wrong, out)), missing=missing, expected=sum(w.risk for w in out), words=len(out)))
        for w, t in zip(out, target):
            if t and loose(t).isalpha() and len(loose(t)) > 3 and t == t.lower() and not merge.known(t):
                changed["unknown"] += 1; changed["exact"] += loose(w.t) == loose(t)
                if loose(w.t) != loose(t) and merge.known(w.t):
                    changed["silent"] += 1; changed["silent_marked"] += w.u; changed["silent_other_kept"] += bool(w.alt and loose(w.alt) == loose(t))
    b = lambda a, c: [round(float(v) * 100, 1) for v in boot([r[a] for r in R], [r[c] for r in R])]
    s = dict(pages=len(R), words=sum(r["wn"] for r in R), cer=b("e", "n"), wer=b("we", "wn"), median_page_cer=round(float(np.median([r["e"] / r["n"] for r in R])) * 100, 1), pages_within_10=round(float(np.mean([r["e"] / r["n"] <= .1 for r in R])) * 100, 1),
             errors_marked=b("bad_marked", "bad"), correct_marked=b("good_marked", "good"), words_missing=round(100 * sum(r["missing"] for r in R) / sum(r["tn"] for r in R), 1), wrong_words=b("bad", "words"), expected_wrong=round(100 * sum(r["expected"] for r in R) / sum(r["words"] for r in R), 1), misspellings=changed)
    return s, R

GROUPS = {"legible": dict(legible=True), "prose": dict(legible=True, only_prose=True), "all": {}, "vision-legible": dict(second=False, legible=True), "vision-all": dict(second=False)}

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("what"); a.add_argument("split", nargs="?", default="dev"); a.add_argument("--group", default=",".join(GROUPS)); a = a.parse_args()
    if a.what == "fit": fit()
    else:
        (ROOT / "eval/results").mkdir(exist_ok=True)
        for name in a.group.split(","):
            s, _ = score(a.split, **GROUPS[name]); (ROOT / "eval/results" / f"ocr_{a.split}_{name}.json").write_text(json.dumps(s, indent=1))
            print(name, " ".join(f"{k}={v}" for k, v in s.items()))
