"""Generate AI essays with local models only. Resumable; one JSON line per essay.

  python eval/generate.py phi4-mini|qwen3-vl|llama3.2 [--only essays|paraphrase]

`qwen3-vl` is the held-out model: it contributes test essays only.
Conditions: "plain" (the assignment as given), "student" (asked to write like a
real student), and "paraphrase" (another model rewrites a finished AI essay).
"""
import argparse, json, pathlib, random, re, sys, urllib.request, zlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "eval"))
import splits
OUT = ROOT / "data/derived/ai"; OUT.mkdir(parents=True, exist_ok=True)
PLAN = {"phi4-mini": {"cal": (60, 30), "test": (140, 70)}, "llama3.2": {"cal": (60, 30), "test": (140, 70)}, "qwen3-vl": {"test": (180, 80)}}
# Rewriting was cut from three models to one, and Llama's essays to the 216 finished, on 2026-12-18 to save time,
# before any of their scores had been seen. The rewritten essays are the held-out model's.
PARA = {"phi4-mini": ("qwen3-vl", 60)}

def topics():
    text = {}
    for l in open(ROOT / "data/derived/human.jsonl"):
        r = json.loads(l)
        k = r["prompt"]
        if r["source"] == "persuade": text.setdefault(k, (r["assignment"], r["dependent"]))
        elif k and k != "None": text.setdefault(k, (None, False))
    return text

def jobs(model):
    rng = random.Random(zlib.crc32(model.encode())); T = topics(); out = []
    for split, (plain, student) in PLAN[model].items():
        names = sorted(n for n in T if splits.split_of(n) == split)
        for cond, n in (("plain", plain), ("student", student)):
            for i in range(n):
                name = names[i % len(names)]; assignment, dependent = T[name]
                task = assignment or f'Write an essay on this topic for an English class: "{name}". State your position and support it with reasons and examples.'
                if dependent: task += "\n(If you do not have the article, use what you know about the subject.)"
                words = rng.choice([250, 350, 450, 550]); grade = rng.choice([8, 9, 10, 11, 12])
                if cond == "plain": msg = f"{task}\n\nWrite about {words} words."
                else: msg = f"You are a grade {grade} student doing this assignment in class. Write it the way a real student your age would, in your own plain words.\n\n{task}\n\nWrite about {words} words. Output only the essay."
                out.append(dict(id=f"A-{model}-{split}-{cond}-{i}", model=model, split=split, condition=cond, prompt=name, max_tokens=int(words * 1.7), message=msg))
    return out

def paraphrase_jobs(model):
    source, n = PARA[model]
    rows = [json.loads(l) for l in open(OUT / f"{source}.jsonl")]
    rows = [r for r in rows if r["split"] == "test" and r["condition"] == "plain"]
    random.Random(3).shuffle(rows)
    return [dict(id=f"A-{model}-para-{r['id']}", model=f"{source}>{model}", split="test", condition="paraphrase", prompt=r["prompt"], max_tokens=900,
                 message="Rewrite this essay completely in different words and sentence structures, keeping its meaning and length. Output only the rewritten essay.\n\n" + r["text"]) for r in rows[:n]]

def clean(t):
    t = re.sub(r"<think>.*?</think>", "", t, flags=re.S).strip()
    t = re.sub(r"^(here('s| is)|sure|certainly|of course)[^\n]{0,160}:?\s*\n+", "", t, flags=re.I)
    t = re.sub(r"\[[^\]\n]{2,60}\]", "", t)
    return re.sub(r"\n{3,}", "\n\n", t).strip()

def batches(model):
    if model == "llama3.2":
        import concurrent.futures as cf
        def one(j):
            body = json.dumps(dict(model="llama3.2:3b", stream=False, messages=[{"role": "user", "content": j["message"]}], options=dict(temperature=0.9, top_p=0.95, num_predict=j["max_tokens"], seed=zlib.crc32(j["id"].encode()) % 2**31))).encode()
            r = urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:11434/api/chat", body, {"Content-Type": "application/json"}), timeout=600)
            return json.loads(r.read())["message"]["content"]
        pool = cf.ThreadPoolExecutor(4)
        return 8, lambda js: list(pool.map(one, js))
    import mlx.core as mx
    from mlx_lm import batch_generate, load
    from mlx_lm.sample_utils import make_sampler
    m, tok = load(str(ROOT / "models" / model)); mx.set_cache_limit(10**9); mx.random.seed(11); sampler = make_sampler(0.9, top_p=0.95)
    def run(js):
        p = [tok.apply_chat_template([{"role": "user", "content": j["message"]}], add_generation_prompt=True) for j in js]
        return batch_generate(m, tok, p, max_tokens=max(j["max_tokens"] for j in js), sampler=sampler).texts
    return 8, run

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("model"); a.add_argument("--only", default="essays"); a = a.parse_args()
    path = OUT / (f"{a.model}.jsonl" if a.only == "essays" else f"para-{a.model}.jsonl")
    done = {json.loads(l)["id"] for l in open(path)} if path.exists() else set()
    todo = [j for j in (jobs(a.model) if a.only == "essays" else paraphrase_jobs(a.model)) if j["id"] not in done]
    # Mixed order so that a partial run is still balanced; similar lengths batch together.
    random.Random(1).shuffle(todo)
    size, run = batches(a.model)
    todo = [j for i in range(0, len(todo), size * 4) for j in sorted(todo[i:i + size * 4], key=lambda j: j["max_tokens"])]
    with open(path, "a") as f:
        for i in range(0, len(todo), size):
            for j, t in zip(todo[i:i + size], run(todo[i:i + size])):
                j = {**j, "text": clean(t)}; j["words"] = len(j["text"].split()); j.pop("message") if a.only != "essays" else None
                f.write(json.dumps(j) + "\n")
            f.flush(); print(a.model, a.only, min(i + size, len(todo)), "/", len(todo), flush=True)
