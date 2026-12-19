"""Score human and AI essays with the app's own scoring path and cache the results.

  python eval/detector_score.py human|ai [--lengths 50,100,150,250,400,0] [--condition clean|...]

Output: eval/work/det/<set>-<condition>-<length>.json  {id: logit}. Length 0 is the whole essay.
"""
import argparse, json, pathlib, sys, time
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "eval")]
import numpy as np
import splits
from inkdetect.detection import assess, model
from inkdetect.text import tokens
OUT = ROOT / "eval/work/det"; OUT.mkdir(parents=True, exist_ok=True)
WINDOW = 400

def cut(text, n):
    t = tokens(text)
    if n == 0: return text
    return text[:t[n - 1].end] if len(t) >= n else None

def essays(kind):
    if kind == "human": return splits.human()
    folder = "extra" if kind == "extra" else "ai"  # extra: ten essays by a frontier model, reported apart
    return [json.loads(l) for f in sorted((ROOT / "data/derived" / folder).glob("*.jsonl")) for l in open(f)]

def score(texts):
    parts = [assess.windows(t, WINDOW) for t in texts]; flat = [p for ps in parts for p in ps]
    z = model.logits(flat); out, i = [], 0
    for ps in parts: out.append(float(np.mean(z[i:i + len(ps)]))); i += len(ps)
    return out

def run(kind, condition, length, rows, change=None, splits_wanted=("cal", "test"), limit=0):
    path = OUT / f"{kind}-{condition}-{length}.json"; have = json.loads(path.read_text()) if path.exists() else {}
    todo = [(r["id"], cut(r["text"], length)) for r in rows if r["split"] in splits_wanted and r["id"] not in have]
    todo = [(i, t) for i, t in todo if t and len(tokens(t)) >= 45][: limit or None]
    start = time.time()
    for k in range(0, len(todo), 256):
        chunk = todo[k:k + 256]; texts = [change(i, t) if change else t for i, t in chunk]
        have.update(zip([i for i, _ in chunk], score(texts))); path.write_text(json.dumps(have))
    print(kind, condition, length, len(have), f"{time.time()-start:.0f}s", flush=True)

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("kind"); a.add_argument("--lengths", default="100,250,400,50,150,0"); a.add_argument("--condition", default="clean"); a.add_argument("--limit", type=int, default=0); a.add_argument("--model", help="only essays by this AI model"); a = a.parse_args()
    import conditions as C
    rows = [r for r in essays(a.kind) if not a.model or r["model"] == a.model]
    for condition in a.condition.split(","):
        change = {"clean": None, "spell": C.corrected_spelling, "light": C.light_edit}.get(condition) if not condition.startswith("read") else C.reading_errors(int(condition[4:]) / 100)
        use = rows
        if condition == "mixed":  # half a student's essay, half an AI essay on the same topic
            human = {}
            for r in splits.human():
                if r["split"] == "test" and r["words"] >= 250: human.setdefault(r["prompt"], []).append(r)
            use = []
            for k, r in enumerate(x for x in rows if x["split"] == "test" and x["condition"] == "plain"):
                h = human.get(r["prompt"]); other = h[k % len(h)] if h else None
                if other: t, u = tokens(other["text"]), tokens(r["text"]); half = 125; use.append({**r, "text": other["text"][:t[half - 1].end] + ". " + r["text"][u[max(0, len(u) - half)].start:]})
        # `change` sees the already shortened text, as it would on a real page.
        for n in map(int, a.lengths.split(",")): run(a.kind, condition, n, use, change, limit=a.limit)
