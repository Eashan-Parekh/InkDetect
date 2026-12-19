"""Two simple baselines, so the neural detector has something to beat.

`style`: 14 surface statistics. `words`: word and word-pair frequencies.
Both are trained on calibration topics (students against two local AI models)
and measured on held-out topics and a held-out AI model.
"""
import json, pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "eval")]
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
import splits
from detector_report import HELD_OUT, quantile_limit, rate
from detector_score import cut, essays
from inkdetect.detection.model import normalise
from inkdetect.writing.stats import _TRANSITION

def style(t):
    w = re.findall(r"[A-Za-z']+", t.lower()); s = [len(x.split()) for x in re.split(r"[.!?]+\s", t) if x.strip()]; n = max(1, len(w))
    return [np.mean(s), np.std(s), np.mean([len(x) for x in w]), np.std([len(x) for x in w]), len(set(w[:100])) / min(100, n), t.count(",") / n, t.count(";") / n, t.count("'") / n, t.count("-") / n, len(_TRANSITION.findall(t)) / n, sum(x in ("i", "my", "me", "we") for x in w) / n, sum(len(x) > 8 for x in w) / n, sum(c.isupper() for c in t) / len(t), sum(x == "the" for x in w) / n]

def main():
    H, A = splits.human(), essays("ai"); out = {}
    for n in (100, 250):
        get = lambda rows, split: [(r, normalise(c)) for r in rows if r["split"] == split and (c := cut(r["text"], n))]
        hc, ht, ac, at = get(H, "cal"), get(H, "test"), get(A, "cal"), get(A, "test"); X = [t for _, t in hc + ac]; y = np.r_[np.zeros(len(hc)), np.ones(len(ac))]
        half = np.arange(len(hc)) % 2 == 0  # limits come from calibration essays the model was not trained on
        train = np.r_[half, np.ones(len(ac), bool)]
        for name, make, f in (("style", lambda: make_pipeline(StandardScaler(), LogisticRegression(max_iter=3000, class_weight="balanced")), lambda ts: np.array([style(t) for t in ts])), ("words", lambda: make_pipeline(TfidfVectorizer(ngram_range=(1, 2), min_df=3, sublinear_tf=True), LogisticRegression(max_iter=3000, class_weight="balanced")), lambda ts: np.array(ts, object))):
            F = f(X); m = make().fit(F[train], y[train]); limit = quantile_limit(m.decision_function(F[:len(hc)][~half]), .005)
            z = m.decision_function(f([t for _, t in at])); who = np.array([("held-out" if r["model"] == HELD_OUT else "seen") + "/" + r["condition"] for r, _ in at])
            out[f"{name}-{n}"] = dict(fpr=rate(m.decision_function(f([t for _, t in ht])), limit), caught={k: rate(z[who == k], limit) for k in sorted(set(who))})
            print(name, n, "FPR", out[f"{name}-{n}"]["fpr"]["rate"], {k: v["rate"] for k, v in out[f"{name}-{n}"]["caught"].items()})
    (ROOT / "eval/results/baseline.json").write_text(json.dumps(out, indent=1))

if __name__ == "__main__": main()
