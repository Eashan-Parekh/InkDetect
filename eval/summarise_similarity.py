"""Collect the held-out similarity results into one file."""
import json, pathlib, re
R = pathlib.Path(__file__).resolve().parent / "results"; out = {"found": {}, "precision": {}}
ok = n = 0
for f in sorted(R.glob("similarity_test_*.txt")):
    t = f.read_text()
    for k, a, b in re.findall(r"found (\w+)\s+(\d+)/(\d+)", t): out["found"][k] = [int(a), int(b)]
    for k, a, b in re.findall(r"precision (exact|near|meaning)\s+(\d+)/(\d+)", t):
        p = out["precision"].setdefault(k, [0, 0]); p[0] += int(a); p[1] += int(b); ok += int(a); n += int(b)
out["precision"]["all"] = [ok, n]; (R / "similarity.json").write_text(json.dumps(out, indent=1)); print(out)
