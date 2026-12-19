"""Set decision limits from calibration essays, then measure them once on held-out essays.

  python eval/detector_report.py            # prints tables, writes eval/results/detection.json
  python eval/detector_report.py --write    # also writes the app's calibration.json

Limits use human essays only. `high` is set so that about 0.5% of calibration
essays exceed it in the worst writer group and worst reading condition; `low`
marks the highest 5%. Nothing here looks at held-out essays to choose a limit.
"""
import argparse, collections, json, pathlib, re, sys
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "eval")]
import splits
from detector_score import OUT, essays
LENGTHS = [50, 100, 150, 250, 400]
HELD_OUT = "qwen3-vl"
# Share of wrongly read words, and the conditions whose essays must all stay within the limits at that level.
LEVELS = [(0.05, ["clean", "spell", "read5"], "read5"), (0.15, ["clean", "spell", "read5", "read15"], "read15"), (0.25, ["clean", "spell", "read5", "read15", "read25"], "read25")]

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

GROUPS = ("English learners", "Other")

def human(condition, n, split, H):
    return {i: z for i, z in load("human", condition, n).items() if H[i]["split"] == split}

def choose(n, conditions, H):
    """Limits from calibration essays only: the strictest writer group and reading condition decides."""
    high, low = [], []
    for c in conditions:
        cal = human(c, n, "cal", H)
        for g in GROUPS:
            v = [z for i, z in cal.items() if group_of(H[i]).startswith(g)]
            if len(v) >= 300: high.append((quantile_limit(v, .005), c, g)); low.append(quantile_limit(v, .05))
    return (max(high)[0], min(max(low), max(high)[0]), max(high)[1:]) if high else None

def by_group(scores, H, limit):
    groups = collections.defaultdict(list)
    for i, z in scores.items():
        r = H[i]; groups[group_of(r)].append(z); groups["topic: " + r["prompt"]].append(z)
        for k in ("gender", "disadvantaged", "race", "grade"):
            if r.get(k): groups[f"{k}: {({'Male': 'M', 'Female': 'F'}).get(r[k], r[k])}"].append(z)
    return {g: rate(v, limit) for g, v in sorted(groups.items()) if len(v) >= 100}

def stuck(text, n):
    """Small models sometimes repeat one phrase until they run out of room. No student would hand that in, so it says
    nothing about finding AI essays. Looks only at the part that was scored."""
    w = re.findall(r"[a-z']+", text.lower())[:n or None]; phrases = [tuple(w[k:k + 4]) for k in range(len(w) - 3)]
    return bool(phrases) and 1 - len(set(phrases)) / len(phrases) > .2

def ai_groups(A, n):
    out = collections.defaultdict(list)
    for c in sorted({f.name.split("-", 1)[1].rsplit("-", 1)[0] for f in OUT.glob("ai-*.json")}):
        for i, z in load("ai", c, n).items():
            r = A.get(i)
            if not r or r["split"] != "test" or stuck(r["text"], n): continue
            kind = r["condition"] if c == "clean" else f"{r['condition']} + {c}"
            out[f"{'held-out model (Qwen3-VL)' if r['model'] == HELD_OUT else r['model']} / {kind}"].append(z); out[f"all models / {kind}"].append(z)
    return out

def newer_ai(cal):
    """Essays by a newer model, judged exactly as the app would judge them: whole text, limits for its length."""
    from inkdetect.detection import assess
    from inkdetect.text import tokens
    scores, found, n = load("extra", "clean", 0), 0, 0
    for r in essays("extra"):
        band, _ = assess.limits_for(len(tokens(r["text"])), 0.0, cal)
        if band and r["id"] in scores: n += 1; found += scores[r["id"]] >= band["high"]
    return dict(n=n, found=int(found), ci=wilson(found, n)) if n else None

def as_used(cal, H, A):
    """Held-out results at every tested length with the limits the app really applies there."""
    from inkdetect.detection import assess
    out = {}
    for n in LENGTHS:
        band, why = assess.limits_for(n, 0.0, cal)
        if not band: out[str(n)] = dict(assessed=False, why=str(why)); continue
        v = human("clean", n, "test", H); high = band["high"]; groups = {g: r for g, r in by_group(v, H, high).items() if not g.startswith("topic")}
        out[str(n)] = dict(assessed=True, limits_from=band["words"], high=high, students=rate(list(v.values()), high), students_mixed_or_higher=rate(list(v.values()), band["low"]),
                           highest_group=max(groups.items(), key=lambda g: g[1]["ci"][0]), found={k: rate(x, high) for k, x in sorted(ai_groups(A, n).items())})
    return out

def main():
    a = argparse.ArgumentParser(); a.add_argument("--write", action="store_true"); a.add_argument("--only", choices=["cal", "all"], default="all"); a = a.parse_args()
    H = {r["id"]: r for r in splits.human()}; A = {r["id"]: r for r in essays("ai")}
    have = {f.name.split("-", 1)[1].rsplit("-", 1)[0] for f in OUT.glob("human-*.json")}; out = {"lengths": {}}
    for n in LENGTHS + [0]:
        levels = []
        for wrong, wanted, own in LEVELS:
            conditions = [c for c in wanted if c in have and load("human", c, n)]
            # Reading errors were tested at 100 and 250 words; other lengths only support well-read text.
            chosen = choose(n, conditions, H) if "clean" in conditions and (own in conditions or wrong == LEVELS[0][0]) else None
            if not chosen: continue
            high, low, why = chosen
            if a.only == "cal": print(f"{n or 'whole'} words, up to {wrong:.0%} wrong: limit {high:.2f}, mixed from {low:.2f}, set by {why}"); continue
            test = {c: human(c, n, "test", H) for c in conditions}; fpr = {c: rate(list(v.values()), high) for c, v in test.items()}
            groups = {c: by_group(v, H, high) for c, v in test.items()}; ai = ai_groups(A, n); suffix = f" + {own}" if f"held-out model (Qwen3-VL) / plain + {own}" in ai else ""
            caught = {k: rate(v, high) for k, v in sorted(ai.items())}; held = caught.get("held-out model (Qwen3-VL) / plain" + suffix)
            worst = max(((c, g, v) for c, gs in groups.items() for g, v in gs.items() if not g.startswith("topic")), key=lambda x: x[2]["ci"][0], default=None)
            checks = {k: bool(v) for k, v in {"false positives at most 1%, upper bound at most 2%, in every condition": all(f["rate"] <= .01 and f["ci"][1] <= .02 for f in fpr.values()),
                      "no writer group clearly above 2%": worst is None or worst[2]["ci"][0] <= .02,
                      "catches at least half of unedited essays from the held-out model": bool(held and held["n"] >= 100 and held["rate"] >= .5)}.items()}
            row = dict(max_wrong=wrong, high=round(high, 3), low=round(low, 3), set_by=why, conditions=conditions, passed=all(checks.values()), checks=checks, fpr=fpr, mixed_or_higher={c: rate(list(v.values()), low) for c, v in test.items()},
                       caught=caught, caught_mixed_or_higher={k: rate(v, low) for k, v in sorted(ai.items())}, held_out=held, groups=groups["clean"], worst_group=worst)
            if wrong == LEVELS[0][0]: row["published_threshold"] = dict(fpr=rate(list(test["clean"].values()), 0.0), caught={k: rate(v, 0.0) for k, v in sorted(ai.items())})
            levels.append(row); show(n, row)
        if levels: out["lengths"][str(n)] = levels
    if a.only == "cal": return
    # Only lengths that were also tested with reading mistakes set limits in the app. A text in between, or longer than
    # the longest, is judged with the limits of the next shorter tested length, which are stricter than its own.
    own = {wrong: o for wrong, _, o in LEVELS}
    def app(r):
        f = max(r["fpr"].values(), key=lambda f: f["ci"][1]); h = r["held_out"] or dict(rate=None, ci=None)
        # "Limited evidence" is shown where fewer than 8 in 10 unedited AI essays were found.
        return dict(max_wrong=r["max_wrong"], passed=r["passed"], low=r["low"], high=r["high"], limited=not (h["rate"] and h["rate"] >= .8), fpr=f["rate"], fpr_ci=f["ci"], tpr=h["rate"], tpr_ci=h["ci"])
    bands = [dict(words=int(n), levels=[app(r) for r in rows]) for n, rows in out["lengths"].items() if n != "0" and all(own[r["max_wrong"]] in r["conditions"] for r in rows)]
    cal = {"enabled": any(v["passed"] for b in bands for v in b["levels"]), "lengths": bands}; newer = newer_ai(cal); out["newer_ai"] = newer; out["as_used"] = as_used(cal, H, A)
    (ROOT / "eval/results").mkdir(exist_ok=True); (ROOT / "eval/results/detection.json").write_text(json.dumps(out, indent=1))
    if a.write:
        path = ROOT / "backend/inkdetect/detection/calibration.json"; old = json.loads(path.read_text())
        path.write_text(json.dumps({**old, "newer_ai": newer, "enabled": cal["enabled"], "version": "calibration-2026-12-18", "lengths": bands}, indent=1)); print("calibration written")

def show(n, r):
    pct = lambda x: f"{x['rate']:.2%} [{x['ci'][0]:.2%}, {x['ci'][1]:.2%}] n={x['n']}"
    print(f"\n== {n or 'whole essay'} words, up to {r['max_wrong']:.0%} of words wrong: limit {r['high']:.2f}, mixed from {r['low']:.2f}, set by {r['set_by']}  PASSED={r['passed']}")
    for c, f in r["fpr"].items(): print(f"   wrongly flagged {c:8s} {pct(f)}   mixed or higher {r['mixed_or_higher'][c]['rate']:.1%}")
    if "published_threshold" in r: print("   wrongly flagged at the published threshold", pct(r["published_threshold"]["fpr"]))
    if r["worst_group"]: print("   highest group", r["worst_group"][:2], pct(r["worst_group"][2]))
    print("   highest topics", [(g, f"{v['rate']:.1%}", v["n"]) for g, v in sorted(r["groups"].items(), key=lambda x: -x[1]["rate"]) if g.startswith("topic")][:3])
    for k, v in r["caught"].items(): print(f"   found {k:52s} {pct(v)}   mixed or higher {r['caught_mixed_or_higher'][k]['rate']:.0%}")
    print("   failed:", [k for k, v in r["checks"].items() if not v])

if __name__ == "__main__": main()
