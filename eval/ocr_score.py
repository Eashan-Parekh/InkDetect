"""Score cached OCR runs.

  python eval/ocr_score.py --split dev [--legible] config [config ...]

Words that fall in regions GNHK marks as printed, scribbled, unreadable or
mathematical are removed from Vision's output before scoring, because the
reference text does not include them. Second-reader output has no positions, so
it cannot be filtered this way; its comparison with Vision therefore uses only
pages with no such regions (`--clean`).
"""
import argparse, collections, json, pathlib, sys
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "eval")]
import gnhk
from inkdetect.ocr.textmetrics import cer, loose, normalise, wer

def inside(box, poly, size):
    import cv2
    cx, cy = (box[0] + box[2]) / 2 * size[0], (box[1] + box[3]) / 2 * size[1]
    return cv2.pointPolygonTest(poly.astype(np.float32).reshape(-1, 1, 2), (float(cx), float(cy)), False) >= 0

def filtered_rows(rec, regions):
    if not regions: return [" ".join(l["text"] for l in r) for r in rec["rows"]]
    s = rec["source_size"]; o = rec["original_size"]
    # `load_upright` only rescales, so normalised boxes are comparable.
    out = []
    for r in rec["rows"]:
        words = [w["t"] for l in r for w in l["words"] if not any(inside(w["o"], p, s) for p in regions)]
        if words: out.append(" ".join(words))
    return out

def bag(truth, guess):
    t = collections.Counter(filter(None, map(loose, normalise(truth).split()))); g = collections.Counter(filter(None, map(loose, normalise(guess).split())))
    hit = sum((t & g).values()); return hit, sum(t.values()), sum(g.values())

def boot(num, den, seed=0, n=2000):
    num, den = np.array(num, float), np.array(den, float); rng = np.random.default_rng(seed)
    i = rng.integers(0, len(num), (n, len(num))); v = num[i].sum(1) / den[i].sum(1)
    return num.sum() / den.sum(), *np.percentile(v, [2.5, 97.5])

def page_index(split):
    return {p["id"]: p for p in gnhk.pages(split, images=False)}

def evaluate(split, config, index, legible=False, clean=False, only=None):
    rows = []
    for f in sorted((ROOT / "eval/work/ocr" / split / config).glob("*.json")):
        rec = json.loads(f.read_text()); page = index[rec["id"]]
        if legible and not page["legible"]: continue
        regions = gnhk.ignore_regions(page["tokens"])
        if clean and regions: continue
        if only is not None and rec["id"] not in only: continue
        truth = " ".join(page["truth"])
        if not truth: continue
        guess = " ".join(filtered_rows(rec, regions)) if "rows" in rec else rec["text"]
        e, n = cer(truth, guess); we, wn = wer(truth, guess); hit, tn, gn = bag(truth, guess)
        el, nl = cer(truth.lower(), guess.lower())
        rows.append(dict(id=rec["id"], e=e, n=n, we=we, wn=wn, hit=hit, tn=tn, gn=gn, el=el, s=sum(rec["seconds"])))
    return rows

def summary(rows):
    c = boot([r["e"] for r in rows], [r["n"] for r in rows]); w = boot([r["we"] for r in rows], [r["wn"] for r in rows])
    return dict(pages=len(rows), cer=c, wer=w, cer_nocase=sum(r["el"] for r in rows) / sum(r["n"] for r in rows),
                median_page_cer=float(np.median([r["e"] / r["n"] for r in rows])),
                word_recall=sum(r["hit"] for r in rows) / sum(r["tn"] for r in rows), word_precision=sum(r["hit"] for r in rows) / max(1, sum(r["gn"] for r in rows)),
                sec_per_page=float(np.mean([r["s"] for r in rows])))

if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("--split", default="dev"); p.add_argument("--legible", action="store_true")
    p.add_argument("--clean", action="store_true"); p.add_argument("--common", action="store_true"); p.add_argument("configs", nargs="*"); a = p.parse_args()
    index = page_index(a.split); base = ROOT / "eval/work/ocr" / a.split
    configs = a.configs or sorted(d.name for d in base.iterdir())
    only = set.intersection(*[{f.stem for f in (base / c).glob("*.json")} for c in configs]) if a.common else None
    for c in configs:
        r = evaluate(a.split, c, index, a.legible, a.clean, only)
        if not r: print(c, "no pages"); continue
        s = summary(r)
        print(f"{c:52s} n={s['pages']:3d} CER {s['cer'][0]*100:5.1f} [{s['cer'][1]*100:.1f},{s['cer'][2]*100:.1f}] nocase {s['cer_nocase']*100:5.1f} med {s['median_page_cer']*100:5.1f} WER {s['wer'][0]*100:5.1f} recall {s['word_recall']*100:5.1f} prec {s['word_precision']*100:5.1f} {s['sec_per_page']:.2f}s")
