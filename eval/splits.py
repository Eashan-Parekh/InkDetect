"""Prompt-disjoint splits for the detector evaluation. Fixed before any scoring."""
import hashlib, json, pathlib, random
ROOT = pathlib.Path(__file__).resolve().parent.parent
DEV = {"Phones and driving"}
CAL = {"Car-free cities", "Driverless cars", "Summer projects", "Cell phones at school", "Community service", '"A Cowboy Who Rode the Waves"', "Seeking multiple opinions"}
TEST = {"Distance learning", "Facial action coding system", "Does the electoral college work?", "Exploring Venus", "Mandatory extracurricular activities", "Grades for extracurricular activities", "The Face on Mars"}

def split_of(prompt):
    for name, s in (("dev", DEV), ("cal", CAL), ("test", TEST)):
        if prompt in s: return name
    h = int(hashlib.sha1(prompt.encode()).hexdigest(), 16) % 100
    return "dev" if h < 8 else "cal" if h < 45 else "test"

def human():
    """Fixed sample: PERSUADE (every identified English learner, plus others) and ELLIPSE. Sizes were cut
    on 2026-12-18 to save computing time, before any held-out score had been looked at."""
    rows = [json.loads(l) for l in open(ROOT / "data/derived/human.jsonl")]
    rng = random.Random(7); rng.shuffle(rows); out = []
    want = {"dev": 150, "cal": 1800, "test": 2100}; ell_cap = {"dev": 50, "cal": 500, "test": 900}; have = dict.fromkeys(want, 0); ell = dict.fromkeys(want, 0); ecap = {"dev": 120, "cal": 700, "test": 1200}; e = dict.fromkeys(want, 0)
    for r in rows:
        s = split_of(r["prompt"]); r["split"] = s
        if r["words"] < 50: continue
        if r["source"] == "ellipse":
            if e[s] < ecap[s]: e[s] += 1; out.append(r)
        elif r["ell"] == "ell":
            if ell[s] < ell_cap[s]: ell[s] += 1; out.append(r)
        elif have[s] < want[s]: have[s] += 1; out.append(r)
    return out

if __name__ == "__main__":
    import collections
    c = collections.Counter((r["split"], r["source"], r["ell"]) for r in human())
    for k in sorted(c): print(k, c[k])
    print({s: len({r["prompt"] for r in human() if r["split"] == s}) for s in ("dev", "cal", "test")})
