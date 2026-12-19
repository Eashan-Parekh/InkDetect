"""Set decision limits from calibration essays, then measure them once on held-out essays.

  python eval/detector_report.py            # prints tables, writes eval/results/detection.json
  python eval/detector_report.py --write    # also writes the app's calibration.json

Limits use human essays only. `high` is set so that about 0.5% of calibration
essays exceed it in the worst writer group and worst reading condition; `low`
marks the highest 5%. Nothing here looks at held-out essays to choose a limit.
"""
import argparse, collections, json, pathlib, sys
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "eval")]
import splits
from detector_score import OUT, essays
LENGTHS = [50, 100, 150, 250, 400]
HELD_OUT = "qwen3-vl"

def wilson(k, n, z=1.96):
    if not n: return [0.0, 1.0]
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d; h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, c - h), 4), round(min(1.0, c + h), 4)]

def rate(values, limit):
    v = np.asarray(values, float); k = int((v >= limit).sum()); return dict(n=len(v), k=k, rate=round(k / max(1, len(v)), 4), ci=wilson(k, len(v)))

def load(kind, condition, length):
    f = OUT / f"{kind}-{condition}-{length}.json"; return json.loads(f.read_text()) if f.exists() else {}

def quantile_limit(values, share):
    """Smallest limit exceeded by at most `share` of the values (conservative order statistic)."""
    v = np.sort(values); k = int(np.floor(share * len(v))); return float(v[len(v) - 1 - k]) + 1e-6

def group_of(r):
    return "English learners (ELLIPSE)" if r["source"] == "ellipse" else "English learners (PERSUADE)" if r["ell"] == "ell" else "Other writers (PERSUADE)"

def main():
    a = argparse.ArgumentParser(); a.add_argument("--write", action="store_true"); a = a.parse_args()
    H = {r["id"]: r for r in splits.human()}; A = {r["id"]: r for r in essays("ai")}
    conditions = sorted({f.name.split("-", 1)[1].rsplit("-", 1)[0] for f in OUT.glob("human-*.json")}); conditions = ["clean"] + [c for c in conditions if c != "clean"]
    out = {"lengths": {}, "conditions": conditions}
    for n in LENGTHS + [0]:
        clean = load("human", "clean", n)
        if not clean: continue
        cal, low = [], []
        for c in conditions:
            s = load("human", c, n); s = s or {}
            for g in ("English learners", "Other"):
                v = [z for i, z in s.items() if H[i]["split"] == "cal" and group_of(H[i]).startswith(g)]
                if len(v) >= 300: cal.append((quantile_limit(v, .005), c, g, len(v))); low.append(quantile_limit(v, .05))
        high, why = max(cal)[0], max(cal)[1:]; lo = min(max(low), high)
        test = {c: {i: z for i, z in load("human", c, n).items() if H[i]["split"] == "test"} for c in conditions}
        row = dict(high=round(high, 3), low=round(lo, 3), set_by=why, calibration_essays=sum(x[3] for x in cal if x[1] == "clean"))
        row["fpr"] = {c: rate(list(v.values()), high) for c, v in test.items() if v}
        row["mixed_or_higher"] = {c: rate(list(v.values()), lo) for c, v in test.items() if v}
        groups = collections.defaultdict(list)
        for i, z in test["clean"].items():
            r = H[i]; groups[group_of(r)].append(z)
            for k in ("gender", "disadvantaged", "race", "grade"):
                if r.get(k): groups[f"{k}: {({'Male': 'M', 'Female': 'F'}).get(r[k], r[k])}"].append(z)
            groups["topic: " + r["prompt"]].append(z)
        row["groups"] = {g: rate(v, high) for g, v in sorted(groups.items()) if len(v) >= 100}
        row["default_threshold_fpr"] = rate(list(test["clean"].values()), 0.0)
        ai = collections.defaultdict(list)
        for c in sorted({f.name.split("-", 1)[1].rsplit("-", 1)[0] for f in OUT.glob("ai-*.json")}):
            for i, z in load("ai", c, n).items():
                r = A.get(i)
                if not r or r["split"] != "test": continue
                family = "held-out model (Qwen3-VL)" if r["model"] == HELD_OUT else r["model"]; kind = r["condition"] if c == "clean" else f"{r['condition']} + {c}"
                ai[f"{family} / {kind}"].append(z); ai[f"all models / {kind}"].append(z) if r["condition"] != "paraphrase" else ai[f"all / {kind}"].append(z)
        row["tpr"] = {k: rate(v, high) for k, v in sorted(ai.items())}; row["tpr_mixed_or_higher"] = {k: rate(v, lo) for k, v in sorted(ai.items())}
        row["tpr_default"] = {k: rate(v, 0.0) for k, v in sorted(ai.items())}
        held = row["tpr"].get("held-out model (Qwen3-VL) / plain"); worst_group = max([g for k, g in row["groups"].items() if not k.startswith("topic")], key=lambda g: g["ci"][0], default=None)
        checks = {"false positives at most 1%, upper bound at most 2%, in every condition": all(f["rate"] <= .01 and f["ci"][1] <= .02 for f in row["fpr"].values()),
                  "no writer group clearly above 2%": worst_group is None or worst_group["ci"][0] <= .02,
                  "at least 3,000 held-out human essays overall": len(load("human", "clean", 100)) >= 3000,
                  "catches at least half of unedited essays from the held-out model": bool(held and held["n"] >= 100 and held["rate"] >= .5)}
        row["checks"] = checks; row["passed"] = all(checks.values()); out["lengths"][str(n)] = row
        f = row["fpr"]["clean"]; print(f"\n== {n or 'whole essay'} words: limit {high:.2f} (mixed {lo:.2f}) set by {why}; PASSED={row['passed']}")
        for c, f in row["fpr"].items(): print(f"   FPR {c:22s} {f['rate']:.2%} [{f['ci'][0]:.2%},{f['ci'][1]:.2%}] n={f['n']}  mixed+ {row['mixed_or_higher'][c]['rate']:.1%}")
        d = row["default_threshold_fpr"]; print(f"   FPR at the published 0.5 threshold {d['rate']:.2%} [{d['ci'][0]:.2%},{d['ci'][1]:.2%}]")
        print("   worst groups:", [(g, f"{v['rate']:.1%}", v["n"]) for g, v in sorted(row["groups"].items(), key=lambda x: -x[1]["rate"])[:4]])
        for k, v in row["tpr"].items(): print(f"   caught {k:48s} {v['rate']:.1%} [{v['ci'][0]:.0%},{v['ci'][1]:.0%}] n={v['n']}  mixed+ {row['tpr_mixed_or_higher'][k]['rate']:.0%}  default {row['tpr_default'][k]['rate']:.0%}")
        print("   failed checks:", [k for k, v in checks.items() if not v])
    (ROOT / "eval/results").mkdir(exist_ok=True); (ROOT / "eval/results/detection.json").write_text(json.dumps(out, indent=1))
    if a.write:
        bands = [dict(words=int(n), passed=r["passed"], low=r["low"], high=r["high"], fpr=max(f["rate"] for f in r["fpr"].values()), fpr_ci=max((f["ci"] for f in r["fpr"].values()), key=lambda c: c[1]),
                      tpr=(h := r["tpr"].get("held-out model (Qwen3-VL) / plain", dict(rate=None, ci=None)))["rate"], tpr_ci=h["ci"]) for n, r in out["lengths"].items() if n != "0"]
        path = ROOT / "backend/inkdetect/detection/calibration.json"; old = json.loads(path.read_text())
        path.write_text(json.dumps({**old, "enabled": any(b["passed"] for b in bands), "version": "calibration-2026-12-18", "lengths": bands}, indent=1))

if __name__ == "__main__": main()
