"""Build one de-duplicated table of human essays from PERSUADE 2.0 and ELLIPSE.

Only the fields needed for evaluation and fairness checks are kept.
Output: data/derived/human.jsonl
"""
import csv, hashlib, io, json, pathlib, re, subprocess, zipfile
ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW, OUT = ROOT / "data/raw", ROOT / "data/derived"
csv.field_size_limit(10**9)

def unzip_text(path, password):
    with zipfile.ZipFile(path) as z: return z.read(z.namelist()[0], pwd=password)

def groups(r):
    """Broad groups, kept only for the fairness check. Empty when not recorded."""
    low = {k.lower(): (v or "").strip() for k, v in r.items() if k}
    return dict(gender=low.get("gender", ""), race=low.get("race_ethnicity", ""), disadvantaged=low.get("economically_disadvantaged", low.get("ses", "")))

def persuade():
    seen = {}
    parts = [open(RAW / "persuade/train.bin", encoding="utf8", errors="replace", newline="")]
    test = RAW / "persuade/test.csv"
    if not test.exists():  # bsdtar decrypts far faster than Python's zipfile
        with open(test, "wb") as f: subprocess.run(["bsdtar", "--passphrase", "persuade_test", "-xOf", str(RAW / "persuade/test.bin")], stdout=f, check=True)
    parts.append(open(test, encoding="utf8", errors="replace", newline=""))
    for f in parts:
        for r in csv.DictReader(f):
            k = r["essay_id_comp"]
            if k in seen: continue
            seen[k] = dict(id="P-" + k, source="persuade", text=r["full_text"], prompt=r["prompt_name"].strip(), assignment=r["assignment"].strip(),
                           dependent=r["task"].startswith("Text"), ell={"Yes": "ell", "No": "non-ell"}.get(r["ell_status"].strip(), "unknown"), grade=r["grade_level"].strip(), **groups(r))
    return list(seen.values())

def ellipse():
    texts = [open(RAW / "ellipse/train.csv", encoding="utf8", errors="replace").read(), unzip_text(RAW / "ellipse/test.zip", b"ellipse_test").decode("utf8", "replace")]
    out = []
    for t in texts:
        for r in csv.DictReader(io.StringIO(t)):
            if r.get("full_text") and r.get("prompt"): out.append(dict(id="E-" + r["text_id_kaggle"], source="ellipse", text=r["full_text"], prompt=r["prompt"].strip(), assignment="", dependent=False, ell="ell", grade=(r.get("grade") or "").strip(), **groups(r)))
    return out

def key(text):
    return hashlib.sha1(re.sub(r"\W+", "", text.lower())[:400].encode()).hexdigest()

if __name__ == "__main__":
    import numpy as np
    rows, seen, dup = [], set(), 0
    for r in persuade() + ellipse():
        r["text"] = r["text"].replace("\r\n", "\n").replace("\u00a0", " ").strip(); r["words"] = len(r["text"].split())
        k = key(r["text"])
        if k in seen: dup += 1; continue
        seen.add(k); rows.append(r)
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "human.jsonl", "w") as f:
        for r in rows: f.write(json.dumps(r) + "\n")
    import collections
    print(len(rows), "essays,", dup, "duplicates removed", collections.Counter(r["source"] for r in rows), collections.Counter((r["source"], r["ell"]) for r in rows))
    print(np.percentile([r["words"] for r in rows], [5, 25, 50, 75, 95]))
