"""Set and test the threshold for "similar meaning" matches.

  python eval/meaning_eval.py tune     # calibration essays: how often unrelated essays on one topic look alike
  python eval/meaning_eval.py test     # held-out: essays rewritten by another model, against their true source

In `tune` every match is a false one, because the essays were written independently.
"""
import collections, json, pathlib, random, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "eval")]
import numpy as np, splits
from inkdetect.similarity import embed, engine

def library(split, per_topic, topics):
    pool = collections.defaultdict(list)
    for r in splits.human():
        if r["split"] == split and not r.get("dependent") and 200 < r["words"] < 500: pool[r["prompt"]].append(r)
    rng = random.Random(8); names = sorted(k for k, v in pool.items() if len(v) >= per_topic)
    return {k: rng.sample(pool[k], per_topic) for k in rng.sample(names, min(topics, len(names)))}

def vectors(rows): return {r["id"]: engine.sentence_vectors(r["text"], embed.embed) for r in rows}

def hit(a, b): return bool(len(a) and len(b) and engine.meaning_chains(a @ b.T))

def tune():
    single, n, false = [], 0, 0
    for name, rows in library("cal", 21, 8).items():
        V = vectors(rows)
        for r in rows[:10]:
            mine = V[r["id"]][1]; others = [V[o["id"]][1] for o in rows if o is not r and len(V[o["id"]][1])]
            if len(mine): single.append(max((mine @ o.T).max() for o in others)); n += 1; false += any(hit(mine, o) for o in others)
    print(n, "essays, each against 20 unrelated ones on the same topic")
    for t in (.82, .86, .90, .94): print(f"one sentence at {t:.2f}: {np.mean([x >= t for x in single]):.1%} of essays have a false match")
    print(f"rule in use {engine.MEANING_RULES}: {false}/{n} = {false/n:.1%}")

def test():
    ai = {}
    for f in (ROOT / "data/derived/ai").glob("*.jsonl"):
        for l in open(f): r = json.loads(l); ai[r["id"]] = r
    cache = {k: vectors(v) for k, v in library("test", 20, 99).items()}; found = false = n = wording = 0
    for r in [r for r in ai.values() if r["condition"] == "paraphrase"]:
        source = ai.get(r["id"].split("-para-", 1)[1]); others = cache.get(r["prompt"])
        if not source or not others or n >= 90: continue
        mine, true = (engine.sentence_vectors(x["text"], embed.embed)[1] for x in (r, source)); n += 1
        found += hit(mine, true); false += any(hit(mine, v) for _, v in others.values())
        wording += any(not m.discounted for m in engine.compare(r["text"], [engine.Source("s", "s", "reference", source["text"])]).matches)
    student = [v[r][1] for v in cache.values() for r in list(v)[:8]]; unrelated = sum(any(hit(v[r][1], v[o][1]) for o in v if o != r) for v in cache.values() for r in list(v)[:8])
    out = dict(rules=engine.MEANING_RULES, rewritten_essays=n, found_by_meaning=int(found), found_by_wording=int(wording), rewritten_essays_matching_unrelated_student_work=int(false), student_essays=len(student), student_essays_with_a_false_match=int(unrelated), compared_with_each=19)
    (ROOT / "eval/results/meaning.json").write_text(json.dumps(out, indent=1)); print(out)

if __name__ == "__main__": {"tune": tune, "test": test}[sys.argv[1]]()
