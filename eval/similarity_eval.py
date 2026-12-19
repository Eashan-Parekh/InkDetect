"""Planted-match evaluation of the similarity engine.

Essays from the *test* prompts. Each case hides a known passage inside an
otherwise unrelated essay, then compares it with a library holding the passage's
true source plus unrelated essays on the SAME prompt (hard negatives).

Only prompts without a reading passage are used. On the others, students copy
from the same article, so unplanned matches are genuine shared text and cannot
be counted as mistakes.

  python eval/similarity_eval.py [--split dev|test] [--meaning]
"""
import argparse, collections, json, pathlib, random, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "eval")]
import numpy as np, splits
from inkdetect.similarity import engine
from inkdetect.text import sentences, tokens
SYN = {"important": "crucial", "people": "persons", "because": "since", "good": "great", "help": "assist", "many": "numerous", "think": "believe", "students": "pupils", "big": "large", "show": "demonstrate", "get": "obtain", "use": "utilize", "also": "additionally", "very": "really", "bad": "poor", "school": "class", "need": "require", "want": "wish", "like": "enjoy", "make": "create"}
OCR = [("rn", "m"), ("cl", "d"), ("h", "b"), ("e", "c"), ("a", "o"), ("n", "u"), ("i", "l"), ("t", "f"), ("v", "r"), ("g", "y")]

def light_edit(words, rng):
    out = []
    for w in words:
        r = rng.random(); k = w.lower().strip(".,;!?")
        if k in SYN and r < .8: out.append(w.lower().replace(k, SYN[k]))
        elif r < .05: continue
        elif r < .10: out += [w, rng.choice(["really", "just", "also", "often"])]
        else: out.append(w)
    return out

def ocr_damage(words, rng, rate=.18):
    out = []
    for w in words:
        if rng.random() < rate and len(w) > 2:
            a, b = rng.choice(OCR); w = w.replace(a, b, 1) if a in w else w[:-1] + rng.choice("aeonrs")
        out.append(w)
    return out

def main():
    p = argparse.ArgumentParser(); p.add_argument("--split", default="dev"); p.add_argument("--cases", type=int, default=40); p.add_argument("--meaning", action="store_true"); p.add_argument("--kinds", default="exact12,exact30,light,ocr,none"); p.add_argument("--library", type=int, default=25); a = p.parse_args()
    rng = random.Random((5 if a.split == "test" else 4) if len(a.kinds) > 20 else a.kinds); pool = collections.defaultdict(list)
    for r in splits.human():
        if r["split"] == ("test" if a.split == "test" else "cal") and r["source"] == "persuade" and not r["dependent"] and 250 < r["words"] < 600: pool[r["prompt"]].append(r)
    embed = None
    if a.meaning:
        from inkdetect.similarity.embed import embed as slow
        cache = {}
        def embed(texts):
            new = [t for t in dict.fromkeys(texts) if t not in cache]
            if new: cache.update(zip(new, slow(new)))
            return np.stack([cache[t] for t in texts])
    paras = []
    for f in (ROOT / "data/derived/ai").glob("para-*.jsonl"): paras += [json.loads(l) for l in open(f)]
    tally = collections.defaultdict(lambda: [0, 0]); reported = collections.defaultdict(lambda: [0, 0]); wrong = []
    for kind in a.kinds.split(","):
        for c in range(a.cases):
            prompt = rng.choice(sorted(pool)); docs = rng.sample(pool[prompt], min(a.library + 1, len(pool[prompt]))); host, library = docs[0], docs[1:]
            src = library[0]; words = src["text"].split(); n = {"exact12": 12, "exact30": 30, "light": 40, "ocr": 40, "none": 0}[kind]
            at = rng.randrange(0, len(words) - n); passage = words[at:at + n]
            planted = {"light": light_edit, "ocr": ocr_damage}.get(kind, lambda w, _: w)(passage, rng)
            hw = host["text"].split(); cut = rng.randrange(20, len(hw) - 20)
            before = " ".join(hw[:cut]); text = before + " " + " ".join(planted) + " " + " ".join(hw[cut:])
            lo, hi = len(before) + 1, len(before) + 1 + len(" ".join(planted))
            res = engine.compare(text, [engine.Source(d["id"], d["id"], "reference", d["text"]) for d in library], prompt=host["assignment"], embed=embed)
            live = [m for m in res.matches if not m.discounted]
            if n:
                got = np.zeros(len(text), bool)
                for m in live:
                    if m.source_id == src["id"] and m.type != "meaning": got[m.start:m.end] = True
                hit = got[lo:hi].mean() > .5; tally[kind][0] += hit; tally[kind][1] += 1
                if not hit: print("  missed", kind, " ".join(planted)[:200], "||", " ".join(passage)[:160], [(m.type, m.words, m.discounted, m.excerpt[:80]) for m in res.matches if m.source_id == src["id"] and m.end > lo and m.start < hi], file=sys.stderr)
            for m in live:
                ok = bool(n) and m.source_id == src["id"] and min(m.end, hi) - max(m.start, lo) > .5 * (m.end - m.start)
                real = m.type == "exact" and m.score > .99 and m.words >= engine.MIN_EXACT  # a genuinely identical run is a true similarity even if unplanned
                reported[m.type][0] += ok or real; reported[m.type][1] += 1
                if not (ok or real): wrong.append((m.type, m.score, m.excerpt[:140], m.source_excerpt[:140]))
                elif not ok: reported["unplanned identical runs"][1] += 1
    for k, (h, n) in tally.items(): print(f"found {k:8s} {h}/{n} = {h/n:.1%}")
    for k, (h, n) in reported.items(): print(f"precision {k:8s} {h}/{n}" + (f" = {h/n:.1%}" if n and 'unpl' not in k else ""))
    rng.shuffle(wrong)
    # Excerpts are student writing: to the screen only, never into the saved results, which are in Git.
    for w in wrong[:8]: print("  wrong:", w, file=sys.stderr)
    return tally, reported

if __name__ == "__main__": main()
