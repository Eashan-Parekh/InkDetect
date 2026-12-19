"""Print the detection results as the tables used in docs/EVALUATION.md. Reads eval/results only.

  python eval/detection_tables.py
"""
import json, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
R = json.loads((ROOT / "eval/results/detection.json").read_text())["lengths"]; HELD = "held-out model (Qwen3-VL) / "
pct = lambda x, d=1: f"{100 * x['rate']:.{d}f}% [{100 * x['ci'][0]:.{d}f}, {100 * x['ci'][1]:.{d}f}]" if x else "not tested"

def rows(head, body):
    print("| " + " | ".join(head) + " |\n|" + "---|" * len(head)); [print("| " + " | ".join(map(str, r)) + " |") for r in body]; print()

def main():
    print("### Gate by length and reading quality\n")
    rows(["Length", "Words wrong, up to", "Limit", "Conditions", "Students wrongly flagged, worst condition", "Highest group", "Held-out AI found", "Gate"],
         [[n, f"{l['max_wrong']:.0%}", l["high"], ", ".join(l["conditions"]), (lambda c: f"{pct(l['fpr'][c], 2)} ({c})")(max(l["fpr"], key=lambda c: l["fpr"][c]["ci"][1])),
           f"{l['worst_group'][1]} ({l['worst_group'][0]}) {pct(l['worst_group'][2], 2)}" if l["worst_group"] else "none large enough", pct(l["held_out"]), "passed" if l["passed"] else "FAILED: " + "; ".join(k for k, v in l["checks"].items() if not v)] for n, ls in R.items() for l in ls])
    print("### Against the publisher's threshold\n")
    rows(["Length", "Students", "Flagged at publisher's threshold", "Flagged at InkDetect's limit", "Held-out AI found, publisher's", "Held-out AI found, InkDetect's"],
         [[n, ls[0]["fpr"]["clean"]["n"], pct(ls[0]["published_threshold"]["fpr"]), pct(ls[0]["fpr"]["clean"], 2), pct(ls[0]["published_threshold"]["caught"].get(HELD + "plain")), pct(ls[0]["caught"].get(HELD + "plain"))] for n, ls in R.items()])
    print("### Found, by kind of AI text (limit for well-read text)\n")
    kinds = sorted({k for ls in R.values() for k in ls[0]["caught"]})
    rows(["AI text"] + [f"{n} words" for n in R], [[k] + [(lambda v: f"{pct(v, 0)} n={v['n']}" if v else "")(ls[0]["caught"].get(k)) for ls in R.values()] for k in kinds])
    print("### Undecided: share in 'mixed signals' (between the two limits)\n")
    gap = lambda l, c: f"{100 * (l['mixed_or_higher'][c]['rate'] - l['fpr'][c]['rate']):.1f}%"
    rows(["Length", "Student essays", "Held-out AI, plain", "Held-out AI, student style"], [[n, gap(ls[0], "clean")] + [(f"{100 * (ls[0]['caught_mixed_or_higher'][HELD + k]['rate'] - ls[0]['caught'][HELD + k]['rate']):.1f}%" if HELD + k in ls[0]["caught"] else "") for k in ("plain", "student")] for n, ls in R.items()])
    print("### Writer groups, clean text, limit for well-read text\n")
    groups = sorted({g for ls in R.values() for g in ls[0]["groups"] if not g.startswith("topic")})
    rows(["Group"] + [f"{n} words" for n in R], [[g] + [(lambda v: f"{pct(v, 2)} n={v['n']}" if v else "")(ls[0]["groups"].get(g)) for ls in R.values()] for g in groups])
    print("### Effect of reading mistakes on students, at the limit for well-read text\n")
    rows(["Length", "Level", "Condition", "Wrongly flagged", "Mixed or higher"], [[n, f"{l['max_wrong']:.0%}", c, pct(l["fpr"][c], 2) + f" n={l['fpr'][c]['n']}", f"{100 * l['mixed_or_higher'][c]['rate']:.1f}%"] for n, ls in R.items() for l in ls for c in l["conditions"]])
    print("### If the indicator appears, how often is it a student's own work? (held-out plain AI, worst false-positive condition)\n")
    out = []
    for n, ls in R.items():
        l = ls[0]
        if not l["held_out"] or not l["passed"]: continue
        f = max(v["rate"] for v in l["fpr"].values()); t = l["held_out"]["rate"]
        out.append([n] + [f"{100 * f * (1 - p) / (f * (1 - p) + t * p):.0f}% / {100 * f * (1 - p) / (f * (1 - p) + 0.37 * p):.0f}%" for p in (.02, .05, .2)])
    rows(["Length", "1 in 50 use AI", "1 in 20", "1 in 5"], out); print("First figure: AI text like the held-out model's. Second: like the newer model's (37% found).")

if __name__ == "__main__": main()
